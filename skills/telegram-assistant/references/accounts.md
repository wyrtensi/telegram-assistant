# `accounts`, `profile`, `dialogs` — extraction rules and scenarios

Part of the telegram-assistant skill: the confirmation policy, the 11-step
algorithm, protected accounts, `/tmp` rules and the shared `--entity` /
`telegram.access` rules in [SKILL.md](../SKILL.md) apply to every command here.
See `docs/accounts.md` for full multi-account configuration, migration, and
parallel HTTP/MCP request contracts.

## Shared multi-account rules

- Global `--account <id>` selects a configured account for CLI commands
  (HTTP uses `X-Telegram-Account`; MCP uses `account_id`).
- Account selection is request-local, so independent accounts execute
  simultaneously. Always keep the same account for an operation and its retries.
- Unknown, disabled, or ambiguous account selections fail before connecting.
- Multi-account MCP mutations require an explicit `account_id`.
- Role selection routes by role with fallback during selection; bound requests
  preserve their executor. Role mutations require a stable request ID as well
  as the domain operation ID for retries.
- Any configuration change written by `accounts` commands requires restarting
  the HTTP/MCP/watcher service. Removal preserves local session files and
  retires the account ID.

## Extraction and flag rules

#### `accounts` / `list`

- Extract: optional `--config` (`-c`).
- Required flags: none.
- From config: reads configured account IDs, labels, enabled state, default
  flag, and roles offline (never connects to Telegram).
- Temp file: no.
- Automation: read-only — run immediately when checking configured accounts.
- Confirmation: not required (read-only).
- Typical errors: config-load errors (surface verbatim).

#### `accounts` / `add`

- Extract: `--id <account_id>`, optional `--source <path>`, `--format`
  (`auto` | `session` | `telethon` | `pyrogram` | `tdata` | `auth-key`),
  optional `--json <profile.json>`, `--account-index <int>`,
  `--tdata-passcode` / `--passcode` (prompts privately in terminal),
  `--api-id`, `--api-hash-file`, `--accounts-dir`.
- Required flags: `--id`.
- From config: writes the new account entry into config and converts/stages
  the session into the configured accounts directory (refuses overwriting an
  existing destination).
- Temp file: local session staging only; never place secret files in the repo.
- Automation: run `--dry-run` first to validate offline. Never ask the human
  to paste TData passcodes, API hashes, or login codes into chat — passcodes
  and secrets stay in local files or hidden terminal prompts. Verify the
  imported account afterwards with `profile get`.
- Confirmation: required after dry-run (bucket 2).
- Typical errors: account ID already exists, retired account ID, destination
  session exists, missing optional `tdata` extra (exit 2).

#### `accounts` / `enable`

- Extract: `--id <account_id>`.
- Required flags: `--id`.
- From config: updates account `enabled` flag in config (requires service restart).
- Temp file: no.
- Automation: run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: unknown account ID (exit 2).

#### `accounts` / `disable`

- Extract: `--id <account_id>`.
- Required flags: `--id`.
- From config: sets account `enabled: false` without deleting local files.
- Temp file: no.
- Automation: run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: unknown account ID (exit 2).

#### `accounts` / `remove`

- Extract: `--id <account_id>`.
- Required flags: `--id`.
- From config: retires the account ID and removes it from config while
  retaining all local session/DB files on disk.
- Temp file: no.
- Automation: run `--dry-run` first; warn the human that the ID will be
  retired and active services must be restarted.
- Confirmation: required (bucket 3 — destructive config lifecycle change).
- Typical errors: unknown account ID, cannot remove active default account
  without changing default first (exit 2).

#### `accounts` / `set-default`

- Extract: `--id <account_id>`.
- Required flags: `--id`.
- From config: updates the default account in config.
- Temp file: no.
- Automation: run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: unknown or disabled account ID (exit 2).

#### `accounts` / `assign-role`

- Extract: `--id <account_id>`, `--role <role_name>`.
- Required flags: `--id` and `--role`.
- From config: binds the account to the named routing role in config.
- Temp file: no.
- Automation: run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: unknown account ID or invalid role name (exit 2).

#### `accounts` / `unassign-role`

- Extract: `--id <account_id>`, `--role <role_name>`.
- Required flags: `--id` and `--role`.
- From config: removes the account from the named routing role in config.
- Temp file: no.
- Automation: run `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: unknown account ID or role not assigned (exit 2).

#### `profile` / `get`

- Extract: optional global `--account <id>`.
- Required flags: none.
- From config: uses the selected account's saved session.
- Temp file: no.
- Automation: read-only — run immediately to verify account identity and
  current username. No `--dry-run`.
- Confirmation: not required (read-only).
- Typical errors: session unauthorized, unknown/disabled `--account`.

#### `profile` / `set-username`

- Extract: `--username <name>`, optional global `--account <id>`.
- Required flags: `--username`.
- From config: uses the selected account's saved session.
- Temp file: no.
- Automation: run `--dry-run` first to check username availability and
  preview the change. An already-matching username writes nothing.
- Confirmation: required after dry-run (bucket 2; honor explicit
  authorization given by the human for the requested username).
- Typical errors: username taken, invalid username format, session
  unauthorized.

#### `dialogs` / `recent`

- Extract: optional global `--account <id>`, optional `--limit` (default 10),
  optional `--messages` (messages per dialog; `0` reads metadata only).
- Required flags: none.
- From config: `telegram.access` READ rules filter the output; the scan is
  bounded to the requested recent dialogs, so restricted dialogs may reduce
  the returned count.
- Temp file: no.
- Automation: read-only — use for general requests like «что нового в
  последних чатах». Results follow Telegram list order (pinned first),
  preserve unread state, and hide Telegram service notification contents.
  Use `messages recent --entity <ref>` when targeting one specific chat.
- Confirmation: not required (read-only).
- Typical errors: session unauthorized, unknown/disabled `--account`.


## Scenarios

### `accounts list` / `profile get` / `dialogs recent`

Request: «Покажи настроенные аккаунты и последние сообщения на аккаунте work.»

1. Read-only — run immediately, no `--dry-run`, no confirmation:

   ```bash
   telegram-assistant accounts list
   telegram-assistant --account work profile get
   telegram-assistant --account work dialogs recent --limit 10 --messages 3
   ```

2. Return the safe metadata and previews verbatim without marking anything read.

### `accounts add` / `profile set-username`

Request: «Зарегистрируй аккаунт reserve_1 из локальной TData-папки и проверь профиль.»

1. Dry-run offline first:

   ```bash
   telegram-assistant accounts add \
     --id reserve_1 \
     --format tdata \
     --source /path/to/tdata \
     --dry-run
   ```

2. Show the validated plan, ask for explicit confirmation, then run without
   `--dry-run` and verify with:

   ```bash
   telegram-assistant --account reserve_1 profile get
   ```
