"""HTTP endpoints for Telegram stories (list, send, delete)."""

from __future__ import annotations

import inspect
import os
import shutil
import tempfile
from collections.abc import Awaitable, Callable
from contextlib import suppress
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from telegram_assistant.access import AccessDenied, AccessLevel
from telegram_assistant.entities import AmbiguousEntityError, EntityNotFoundError
from telegram_assistant.folders import TelethonFolderBackend
from telegram_assistant.http_api.access import (
    build_authorizer,
    resolve_entity_chat_id,
    translate_access_error,
    translate_flood_wait_http,
)
from telegram_assistant.http_api.auth import BearerAuth
from telegram_assistant.messages import (
    decode_base64_attachment,
    make_url_downloader,
    validate_file_urls,
)
from telegram_assistant.stories import (
    TelethonStoriesBackend,
    delete_stories,
    list_stories,
    send_story,
)
from telegram_assistant.worker.queue import FloodWaitError

_MAX_STORY_BASE64_BYTES = 20 * 1024 * 1024
_STORY_LOCAL_FILE_ERROR = (
    "HTTP server-local file paths are not supported; pass file_base64 with "
    "filename or file_url"
)


class StorySendBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file: str | None = None
    file_base64: str | None = None
    filename: str = "story.jpg"
    file_url: str | None = None
    caption: str | None = None
    privacy: str = "all"
    pinned: bool = False
    noforwards: bool = False
    period: int | None = None
    telegram_chat_id: int | None = None
    entity: str | int | None = None


class StoryDeleteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    story_ids: list[int] = Field(min_length=1)
    telegram_chat_id: int | None = None
    entity: str | int | None = None


async def _get_stories_backends(request: Request):
    override = getattr(request.app.state, "stories_backend", None)
    if override is not None:
        return override, getattr(request.app.state, "folder_backend", None)
    manager = getattr(request.app.state, "session_manager", None)
    if manager is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram session manager is not available",
        )
    client = await manager.get_client()
    if not await client.is_user_authorized():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram session is not authorized",
        )
    return TelethonStoriesBackend(client), TelethonFolderBackend(client)


async def _resolve_peer(
    request: Request,
    *,
    telegram_chat_id: int | None,
    entity: str | int | None,
) -> int | None:
    if telegram_chat_id is not None and entity is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at most one of telegram_chat_id or entity",
        )
    if entity is not None:
        return await resolve_entity_chat_id(request, entity)
    return telegram_chat_id


async def run_stories_action(
    request: Request,
    action: str,
    payload: dict[str, Any],
    *,
    before_mutate: Callable[[int | None, Any], Awaitable[None] | None] | None = None,
) -> dict[str, Any]:
    try:
        if action == "send" and payload.get("file") is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=_STORY_LOCAL_FILE_ERROR,
            )
        backend, folder_backend = await _get_stories_backends(request)
        peer_id = await _resolve_peer(
            request,
            telegram_chat_id=payload.get("telegram_chat_id"),
            entity=payload.get("entity"),
        )
        if before_mutate is not None:
            hook_res = before_mutate(peer_id, backend)
            if inspect.isawaitable(hook_res):
                await hook_res
        authorizer = build_authorizer(request, folder_backend=folder_backend)

        if action == "list":
            res = await list_stories(
                backend=backend, peer_id=peer_id, authorizer=authorizer
            )
            return res.to_dict()
        if action == "send":
            file_base64 = payload.get("file_base64")
            file_url = payload.get("file_url")
            has_b64 = file_base64 is not None
            has_url = file_url is not None
            if sum([has_b64, has_url]) != 1:
                raise ValueError("provide exactly one of file_base64 or file_url")
            if has_b64:
                raw_filename = str(payload.get("filename") or "story.jpg")
                data = decode_base64_attachment(
                    filename=raw_filename,
                    content_b64=str(file_base64),
                    max_bytes=_MAX_STORY_BASE64_BYTES,
                )
                safe_name = os.path.basename(raw_filename.strip())
                if safe_name in {"", ".", ".."}:
                    raise ValueError(f"invalid story filename: {raw_filename!r}")
                with tempfile.TemporaryDirectory(prefix="tg-story-") as tmpdir:
                    dest = Path(tmpdir) / safe_name
                    dest.write_bytes(data)
                    res = await send_story(
                        backend=backend,
                        file=str(dest),
                        peer_id=peer_id,
                        caption=payload.get("caption"),
                        privacy=payload.get("privacy", "all"),
                        pinned=bool(payload.get("pinned", False)),
                        noforwards=bool(payload.get("noforwards", False)),
                        period=payload.get("period"),
                        authorizer=authorizer,
                    )
                return res.to_dict()
            url_str = str(file_url)
            validate_file_urls([url_str])
            if peer_id is not None:
                await authorizer.require(peer_id, AccessLevel.WRITE)
            downloader = make_url_downloader(
                fetcher=getattr(request.app.state, "attachment_fetcher", None)
            )
            downloaded_path: str | None = None
            with tempfile.TemporaryDirectory(prefix="tg-story-") as tmpdir:
                try:
                    downloaded_path = await downloader(url_str)
                    dl_path = Path(downloaded_path)
                    fallback_name = os.path.basename(
                        str(payload.get("filename") or "story.jpg").strip()
                    )
                    if fallback_name in {"", ".", ".."}:
                        fallback_name = "story.jpg"
                    target_name = dl_path.name if dl_path.suffix else fallback_name
                    dest = Path(tmpdir) / target_name
                    shutil.move(downloaded_path, dest)
                    downloaded_path = None
                    res = await send_story(
                        backend=backend,
                        file=str(dest),
                        peer_id=peer_id,
                        caption=payload.get("caption"),
                        privacy=payload.get("privacy", "all"),
                        pinned=bool(payload.get("pinned", False)),
                        noforwards=bool(payload.get("noforwards", False)),
                        period=payload.get("period"),
                        authorizer=authorizer,
                    )
                finally:
                    if downloaded_path is not None:
                        with suppress(OSError):
                            os.unlink(downloaded_path)
            return res.to_dict()
        if action == "delete":
            res = await delete_stories(
                backend=backend,
                story_ids=payload["story_ids"],
                peer_id=peer_id,
                authorizer=authorizer,
            )
            return res.to_dict()
        raise ValueError(f"Unknown stories action: {action}")
    except HTTPException:
        raise
    except AccessDenied as exc:
        raise translate_access_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except EntityNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except AmbiguousEntityError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except FloodWaitError as exc:
        raise translate_flood_wait_http(exc) from exc


def build_router() -> APIRouter:
    router = APIRouter(dependencies=[BearerAuth])

    @router.get("/stories")
    async def stories_list_endpoint(
        request: Request,
        telegram_chat_id: int | None = Query(None),
        entity: str | None = Query(None),
    ) -> dict[str, Any]:
        return await run_stories_action(
            request,
            "list",
            {"telegram_chat_id": telegram_chat_id, "entity": entity},
        )

    @router.post("/stories/send")
    async def stories_send_endpoint(
        body: StorySendBody, request: Request
    ) -> dict[str, Any]:
        return await run_stories_action(request, "send", body.model_dump())

    @router.delete("/stories")
    async def stories_delete_endpoint(
        body: StoryDeleteBody, request: Request
    ) -> dict[str, Any]:
        return await run_stories_action(request, "delete", body.model_dump())

    return router
