# `watcher` — extraction rules and scenarios

Part of the telegram-assistant skill: the confirmation policy, the 11-step
algorithm, protected accounts, `/tmp` rules and the shared `--entity` /
`telegram.access` rules in [SKILL.md](../SKILL.md) apply to every command here.
See `docs/accounts.md` for watcher configuration and service integration.

## Extraction and flag rules

#### `watcher` / `status`

- Extract: optional global `--account <id>` (filters status to that account),
  optional `--config` (`-c`).
- Required flags: none.
- From config: reads persisted watcher status offline from SQLite without
  opening a Telethon connection.
- Temp file: no.
- Automation: read-only — run immediately, no `--dry-run`.
- Confirmation: not required (read-only).
- Typical errors: database/config errors (surface verbatim).

#### `watcher` / `events`

- Extract: optional `--after <event_id>`, `--limit` (1..1000, default 100),
  `--consumer-id <id>`, `--account-id <id>` (or global `--account`),
  `--chat-id <int>`, `--topic-id <int>`, `--folder <name>`,
  `--kind` / `--kinds` (repeatable), `--since <iso>`, `--until <iso>`,
  `--include-duplicates`, `--query` (`-q`).
- Required flags: none.
- From config: reads the local SQLite journal strictly offline
  (`local_only=True`, never opens a competing Telethon connection on the
  `.session` file). Under restricted `telegram.access` policies, reading
  requires a valid READ grant; unrestricted profiles read offline directly.
- Temp file: no.
- Automation: read-only — run immediately, no `--dry-run`.
- Confirmation: not required (read-only).
- Typical errors: `Conflicting account selectors` (exit 2), access policy
  errors (exit 1).

#### `watcher` / `ack`

- Extract: `--consumer-id <id>`, `--last-event-id <int>`.
- Required flags: `--consumer-id` and `--last-event-id`.
- From config: persists the named consumer cursor in the local SQLite
  watcher journal.
- Temp file: no.
- Automation: none — state-changing local cursor update (no `--dry-run`
  flag). Show the consumer ID and target event ID, confirm, then run.
- Confirmation: required (bucket 2).
- Typical errors: invalid consumer ID or negative event ID (exit 1).

#### `watcher` / `run`

- Extract: optional `--config` (`-c`). Do **not** pass global `--account`
  (watcher run always uses the configured watcher role).
- Required flags: none, but `watcher.enabled: true` and its role must be
  configured in `data/config.yml`.
- From config: runs the foreground event collector until interrupted; stops
  automatically on configuration changes.
- Temp file: no.
- Automation: long-running foreground process (bucket 3). Confirm with the
  human before starting; normally the human runs it in a dedicated terminal
  or via the service lifespan.
- Confirmation: required (bucket 3).
- Typical errors: `Watcher run uses the configured watcher role`,
  `Set watcher.enabled=true and configure its role first` (exit 2).


## Scenarios

### `watcher status` / `events` / `ack`

Request: «Покажи статус watcher и последние события по чату -1001234567890.»

1. Read-only — run immediately, no `--dry-run`, no confirmation:

   ```bash
   telegram-assistant watcher status
   telegram-assistant watcher events --chat-id -1001234567890 --limit 20
   ```

2. If the human asks to advance a consumer cursor afterwards, confirm the
   consumer ID and `last_event_id`, then run:

   ```bash
   telegram-assistant watcher ack --consumer-id sync_worker --last-event-id 420
   ```
