"""Helpers for resolving bare numeric chat IDs against Telethon entity caches."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from telegram_assistant.telegram_client.errors import translate_flood_wait


async def resolve_chat_input_entity(client: Any, chat_id: int | str) -> Any:
    """Resolve *chat_id* to a Telethon input peer, probing channel/chat on bare IDs.

    When a fresh ``.session`` has not cached a supergroup/basic-group yet and the
    caller supplies its bare positive ``chat_id`` (without ``-100``), Telethon's
    ``get_input_entity(chat_id)`` assumes ``PeerUser`` and raises ``ValueError``.
    On that cache miss, probe ``PeerChannel(chat_id)`` and ``PeerChat(chat_id)``
    first, then fall back to ``iter_dialogs()``.
    """
    try:
        return await client.get_input_entity(chat_id)
    except ValueError as original_exc:
        if not (
            isinstance(chat_id, int)
            and not isinstance(chat_id, bool)
            and chat_id > 0
        ):
            raise
        try:
            from telethon.tl.types import PeerChannel, PeerChat
        except ImportError:  # pragma: no cover - Telethon absent in minimal env
            raise original_exc from None

        for peer_cls in (PeerChannel, PeerChat):
            try:
                return await client.get_input_entity(peer_cls(chat_id))
            except Exception as exc:
                translated = translate_flood_wait(exc)
                if translated is not exc:
                    raise translated from exc
                continue

        iter_dialogs = getattr(client, "iter_dialogs", None)
        if callable(iter_dialogs):
            try:
                async for dialog in iter_dialogs():
                    entity = getattr(dialog, "entity", None)
                    if entity is None:
                        continue
                    if int(getattr(entity, "id", 0)) == chat_id:
                        return await client.get_input_entity(entity)
            except Exception as exc:
                translated = translate_flood_wait(exc)
                if translated is not exc:
                    raise translated from exc

        raise original_exc


async def call_with_chat_peer_fallback[T](
    client: Any,
    chat_id: int | str,
    sender: Callable[[Any], Awaitable[T]],
) -> T:
    """Call *sender(chat_id)* and fall back to a probed peer on uncached positive IDs.

    Preserves passing raw *chat_id* first for compatibility with unit-test
    doubles that only implement ``send_message`` / ``send_file``, retrying once
    with :func:`resolve_chat_input_entity` if Telethon rejects an uncached bare
    positive ID as ``PeerUser``.
    """
    try:
        return await sender(chat_id)
    except ValueError as exc:
        if (
            isinstance(chat_id, int)
            and not isinstance(chat_id, bool)
            and chat_id > 0
            and "Could not find the input entity" in str(exc)
        ):
            peer = await resolve_chat_input_entity(client, chat_id)
            return await sender(peer)
        raise
