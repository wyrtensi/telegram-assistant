# `invites` — extraction rules and scenarios

Part of the telegram-assistant skill: the confirmation policy, the 11-step
algorithm, protected accounts, `/tmp` rules and the shared `--entity` /
`telegram.access` rules in [SKILL.md](../SKILL.md) apply to every command here.

Never place real Telegram invite links in examples, logs, or summaries when
anonymization applies; always refer to links using placeholders like
`<invite_link>` or `<invite_hash>`.

## Extraction and flag rules

#### `invites` / `primary`

- Extract: chat reference (`--chat-id` / `--entity`).
- Required flags: exactly one chat reference.
- From config: none.
- Temp file: no.
- Automation: read-only — fetches the active primary permanent invite link.
- Confirmation: not required (read-only, READ-gated).
- Typical errors: `access denied ...` (exit 3), caller lacks invite-view
  rights, entity not-found (exit 2).

#### `invites` / `create`

- Extract: chat reference (`--chat-id` / `--entity`), optional `--title`,
  optional `--expire-seconds`, optional `--usage-limit`, optional
  `--request-needed` (creates a join-request link; cannot be combined with
  `--usage-limit`), optional `--revoke-permanent`.
- Required flags: exactly one chat reference.
- From config: none.
- Temp file: no.
- Automation: none — WRITE-gated. Run `--dry-run` first and show the expiry,
  usage limit, and join-request mode in the plan.
- Confirmation: required (bucket 2).
- Typical errors: combining `--usage-limit` with `--request-needed` (exit 2),
  `access denied ...` (exit 3), missing `invite_users` right.

#### `invites` / `list`

- Extract: chat reference (`--chat-id` / `--entity`), optional `--revoked`
  (list revoked links instead of active), optional `--limit`, optional
  `--admin <ref>` or `--all-admins`.
- Required flags: exactly one chat reference.
- From config: none.
- Temp file: no.
- Automation: read-only — run immediately, no `--dry-run`.
- Confirmation: not required (read-only, READ-gated).
- Typical errors: `access denied ...` (exit 3), entity not-found (exit 2).

#### `invites` / `importers`

- Extract: chat reference (`--chat-id` / `--entity`), optional `--link`,
  optional `--limit`.
- Required flags: exactly one chat reference.
- From config: none.
- Temp file: no.
- Automation: read-only — lists users who joined via invite links.
- Confirmation: not required (read-only, READ-gated).
- Typical errors: `access denied ...` (exit 3), unknown link (exit 2).

#### `invites` / `edit`

- Extract: `--link <invite_link>`, chat reference (`--chat-id` / `--entity`),
  optional `--title`, `--expire-seconds`, `--usage-limit`,
  `--request-needed`/`--no-request-needed`.
- Required flags: `--link` and exactly one chat reference.
- From config: none.
- Temp file: no.
- Automation: none — WRITE-gated. Run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: invalid link, `access denied ...` (exit 3).

#### `invites` / `revoke`

- Extract: `--link <invite_link>`, chat reference (`--chat-id` / `--entity`),
  optional `--delete` (also delete the revoked link).
- Required flags: `--link` and exactly one chat reference.
- From config: none.
- Temp file: no.
- Automation: none — WRITE-gated. Run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: link not found or already revoked, `access denied ...` (exit 3).

#### `invites` / `delete-revoked`

- Extract: chat reference (`--chat-id` / `--entity`), optional `--admin <ref>`.
- Required flags: exactly one chat reference.
- From config: none.
- Temp file: no.
- Automation: none — bulk-deletes all revoked invite links for the chat/admin.
  Run `--dry-run` first.
- Confirmation: required (bucket 3 — bulk/destructive).
- Typical errors: `access denied ...` (exit 3), missing admin rights.

#### `invites` / `check`

- Extract: `--link <invite_link_or_hash>`.
- Required flags: `--link`.
- From config: none.
- Temp file: no.
- Automation: read-only — inspects invite metadata before joining.
- Confirmation: not required (read-only).
- Typical errors: expired or invalid invite hash.

#### `invites` / `join`

- Extract: `--link <invite_link_or_hash>`.
- Required flags: `--link`.
- From config: none.
- Temp file: no.
- Automation: run `invites check` first if the target chat is unknown, then
  `invites join --dry-run`.
- Confirmation: required (bucket 2).
- Typical errors: expired/invalid invite hash, join request sent (pending
  approval), `PeerFloodAccountError`.

#### `invites` / `requests`

- Extract: chat reference (`--chat-id` / `--entity`), optional `--link`,
  optional `--limit`.
- Required flags: exactly one chat reference.
- From config: none.
- Temp file: no.
- Automation: read-only — lists pending join requests for the chat.
- Confirmation: not required (read-only, READ-gated).
- Typical errors: `access denied ...` (exit 3), missing admin rights.

#### `invites` / `approve`

- Extract: chat reference (`--chat-id` / `--entity`), `--user <ref>`.
- Required flags: exactly one chat reference and `--user`.
- From config: none.
- Temp file: no.
- Automation: none — WRITE-gated. Run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: user has no pending join request, `access denied ...` (exit 3).

#### `invites` / `decline`

- Extract: chat reference (`--chat-id` / `--entity`), `--user <ref>`.
- Required flags: exactly one chat reference and `--user`.
- From config: none.
- Temp file: no.
- Automation: none — WRITE-gated. Run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: user has no pending join request, `access denied ...` (exit 3).

#### `invites` / `handle-all-requests`

- Extract: chat reference (`--chat-id` / `--entity`), `--approve` or
  `--decline`, optional `--link`.
- Required flags: exactly one chat reference and one of `--approve`/`--decline`.
- From config: none.
- Temp file: no.
- Automation: run `invites requests` first so the human sees who is pending,
  then run `--dry-run`.
- Confirmation: required (bucket 3 — bulk).
- Typical errors: `access denied ...` (exit 3), missing admin rights.


## Scenarios

### `invites create` / `list` / `revoke`

Request: «Создай одноразовую инвайт-ссылку для клиента в чате -1001234567890 на 24 часа.»

1. Resource/action: `invites` / `create`.
2. Dry-run:

   ```bash
   telegram-assistant invites create \
     --chat-id -1001234567890 \
     --title "Client invite" \
     --usage-limit 1 \
     --expire-seconds 86400 \
     --dry-run
   ```

3. Present the plan, confirm via `AskUserQuestion`, and run without `--dry-run`.

### `invites requests` / `approve`

Request: «Проверь заявки на вступление в чат -1001234567890 и одобри @member_username.»

1. Run read-only `invites requests`:

   ```bash
   telegram-assistant invites requests --chat-id -1001234567890
   ```

2. Dry-run approval:

   ```bash
   telegram-assistant invites approve \
     --chat-id -1001234567890 \
     --user @member_username \
     --dry-run
   ```

3. Confirm via `AskUserQuestion`, then run without `--dry-run`.
