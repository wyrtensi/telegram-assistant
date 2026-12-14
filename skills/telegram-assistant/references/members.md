# `members` — extraction rules and scenarios

Part of the telegram-assistant skill: the confirmation policy, the 11-step
algorithm, protected accounts, `/tmp` rules and the shared `--entity` /
`telegram.access` rules in [SKILL.md](../SKILL.md) apply to every command here.

## Extraction and flag rules

#### `members` / `bulk-add`

- Extract: chat reference, users (with role), optional `--operation-id`.
- Required flags: chat reference, and at least one of `--file`,
  `--user`, `--admin`.
- From config: `--folder-name` default.
- Temp file: yes when there are several users — write CSV (`user,role`)
  or JSON to `/tmp/telegram-assistant-users.csv`. Inline
  `--user`/`--admin` flags are fine for one or two entries.
- Automation: build the file from the request; pass `--admin` for
  managers/leads, `--user` for everyone else.
- Confirmation: required after dry-run; the plan must list users that
  are already in the chat and users the dry-run says cannot be added.
- Typical errors: `no users supplied: use --file, --user, or --admin`,
  role validation errors, `BulkMemberAddNeedsReview` for users that
  need manual handling, `PeerFloodAccountError` (aborts immediately and
  quarantines the account — never retry bulk adds on a quarantined account),
  `InviteOnlyViolationError`.

#### `members` / `bulk-remove`

- Extract: chat reference and list of users; `--mode` (`ban_unban` for
  kick, `ban` for permanent blacklist) when the human is specific.
- Required flags: chat reference and at least one of `--file`/`--user`;
  the real run also needs `--yes`.
- From config: `--folder-name` default; the protected-user set is read
  from `telegram.reserve_admins`, `telegram.reserve_members`, and the
  hard-coded `@planfix_bot`.
- Temp file: yes for multi-user removals — `/tmp/telegram-assistant-users.csv`
  (one user per line is enough).
- Automation: always run `--dry-run` first, even for a single user.
  Never include a protected user without an explicit human ask, and
  never add `--force` on the agent's own initiative.
- Confirmation: required after dry-run, must list every user the
  dry-run would touch; if any are protected, the plan must name them
  and the agent asks again before adding `--force`.
- Typical errors: `refusing to remove without --yes (or use --dry-run
  to preview)`, protected-account refusals, `BulkMemberRemoveNeedsReview`.

#### `members` / `promote`

- Extract: chat reference (`--chat-id` / `--chat-name` / `--entity`),
  `--user`, optional `--rank` (custom admin title), and granular
  `ChatAdminRights` booleans: `--change-info`/`--no-change-info`,
  `--post-messages`/`--no-post-messages`, `--edit-messages`/`--no-edit-messages`,
  `--delete-messages`/`--no-delete-messages`, `--ban-users`/`--no-ban-users`,
  `--invite-users`/`--no-invite-users`, `--pin-messages`/`--no-pin-messages`,
  `--manage-topics`/`--no-manage-topics`, `--manage-call`/`--no-manage-call`,
  `--add-admins`/`--no-add-admins`, `--anonymous`/`--no-anonymous`,
  `--other`/`--no-other`.
- Required flags: exactly one chat reference and `--user`.
- From config: `--folder-name` default when resolving `--chat-name`.
- Temp file: no.
- Automation: none — WRITE-gated admin promotion. Run `--dry-run` first and
  show the exact `ChatAdminRights` flags and `--rank` in the plan.
- Confirmation: required (bucket 2).
- Typical errors: `access denied ...` (exit 3), caller lacks `add_admins`
  right, user is not a member of the supergroup, entity not-found (exit 2).

#### `members` / `demote`

- Extract: chat reference (`--chat-id` / `--chat-name` / `--entity`),
  `--user`, optional `--rank`, optional `--force` (only if human approves
  demoting a protected account).
- Required flags: exactly one chat reference and `--user`.
- From config: `--folder-name` default; protected accounts set.
- Temp file: no.
- Automation: none — revokes all admin privileges without kicking the user.
  Never pass `--force` on the agent's own initiative.
- Confirmation: required after dry-run (bucket 2).
- Typical errors: protected-account refusal without `--force`,
  `access denied ...` (exit 3), entity not-found (exit 2).

#### `members` / `restrict`

- Extract: chat reference (`--chat-id` / `--chat-name` / `--entity`),
  `--user`, optional `--until` (ISO-8601 timestamp or unix seconds; omit
  for permanent), granular toggles (`--restrict-messages`/`--allow-messages`,
  `--restrict-media`/`--allow-media`, `--restrict-stickers`/`--allow-stickers`,
  `--restrict-gifs`/`--allow-gifs`, `--restrict-games`/`--allow-games`,
  `--restrict-inline`/`--allow-inline`, `--restrict-links`/`--allow-links`,
  `--restrict-polls`/`--allow-polls`), optional `--force`.
- Required flags: exactly one chat reference and `--user`.
- From config: `--folder-name` default; protected accounts set.
- Temp file: no.
- Automation: none — mutes or restricts a member without kicking them.
  Never pass `--force` on the agent's own initiative.
- Confirmation: required after dry-run (bucket 2).
- Typical errors: protected-account refusal without `--force`,
  `access denied ...` (exit 3), cannot restrict an admin (demote first).

#### `members` / `unban`

- Extract: chat reference (`--chat-id` / `--chat-name` / `--entity`),
  `--user`.
- Required flags: exactly one chat reference and `--user`.
- From config: `--folder-name` default.
- Temp file: no.
- Automation: none — clears ban and restrictions (`ChatBannedRights` reset).
- Confirmation: required after dry-run (bucket 2).
- Typical errors: `access denied ...` (exit 3), entity not-found (exit 2).

#### `members` / `list`

- Extract: chat reference (`--chat-id` / `--chat-name` / `--entity`),
  optional `--user` (single-user membership check), or optional `--filter`
  (`all` | `admins` | `bots`), `--query`, `--limit` (default 200).
- Required flags: exactly one chat reference.
- From config: `--folder-name` default.
- Temp file: no.
- Automation: read-only — run immediately, no `--dry-run`, no confirmation.
- Confirmation: not required (read-only, READ-gated).
- Typical errors: `exactly one of --chat-id, --chat-name, or --entity must
  be supplied`, `unknown filter '...'` (exit 2), `access denied ...` (exit 3).


## Scenarios

### `members bulk-add`

Request: «Добавь @employee_username и @member_username в чат
Клиент / проект, @manager_username — админом.»

1. Resource/action: `members` / `bulk-add`.
2. Prepare `/tmp/telegram-assistant-users.csv`:

   ```csv
   user,role
   @employee_username,member
   @member_username,member
   @manager_username,admin
   ```

3. Dry-run:

   ```bash
   telegram-assistant members bulk-add \
     --chat-name "Клиент / проект" \
     --file /tmp/telegram-assistant-users.csv \
     --dry-run
   ```

4. Show planned actions, users already in the chat, users the dry-run
   says cannot be added.
5. Wait for confirmation. Real run uses the same command without
   `--dry-run`.

### `members bulk-remove`

Request: «Убери @employee_username из чата Клиент / проект.»

1. Resource/action: `members` / `bulk-remove`.
2. Always start with `--dry-run`. For more than one user, write
   `/tmp/telegram-assistant-users.csv` with one user per line.
   For a single user, an inline `--user @employee_username` is fine.
3. Dry-run:

   ```bash
   telegram-assistant members bulk-remove \
     --chat-name "Клиент / проект" \
     --user @employee_username \
     --dry-run
   ```

4. Show every user the dry-run would touch. If any user is in the
   protected set (configured reserve accounts or `@planfix_bot`), name
   them, refuse to add `--force` on initiative, and ask whether to
   proceed.
5. After explicit confirmation, run without `--dry-run` and with
   `--yes`. Only add `--force` when the human approves it for the
   specific protected users named in the plan.

### `members promote` / `demote` / `restrict` / `unban`

Request: «Выдай @manager_username права админа в чате Клиент / проект с правом назначать админов и титулом "Менеджер".»

1. Resource/action: `members` / `promote`.
2. Dry-run:

   ```bash
   telegram-assistant members promote \
     --chat-name "Клиент / проект" \
     --user @manager_username \
     --add-admins \
     --rank "Менеджер" \
     --dry-run
   ```

3. Show the resolved chat, user, rank, and full rights matrix from the
   dry-run output. Wait for explicit confirmation, then re-run without
   `--dry-run`.
4. To revoke admin rights without kicking, use `members demote --user ... --dry-run`;
   to mute/restrict, use `members restrict --user ... --dry-run`;
   to lift ban/restrictions, use `members unban --user ... --dry-run`.

### `members list`

Request: «Кто состоит в чате Клиент / проект?» / «Есть ли
@planfix_bot в этих чатах?»

1. Resource/action: `members` / `list`. Read-only — run it immediately,
   no `--dry-run` (there is none), no confirmation.
2. Membership of one user is a **separate mode**: `--user <ref>` answers
   it with a single request per chat and returns `is_member` plus the
   role. Never use `members bulk-add --dry-run` for this — it plans an
   add without checking membership (`action: would_add` even for a user
   who is already there), so it answers a different question.

   ```bash
   telegram-assistant members list \
     --chat-name "Клиент / проект" \
     --user @planfix_bot
   ```

3. Full roster: omit `--user`. `--filter all|admins|bots` picks the
   Telegram-side filter, `--query <substring>` searches by
   username/first/last name (server-side for the default filter), and
   `--limit` caps the walk (default 200). `--user` and `--query` are
   mutually exclusive.
4. Read the reply: `participants_count` is the chat's total and
   `truncated: true` means the walk stopped early (limit reached, or
   Telegram's ~10k ceiling on a full enumeration) — say so instead of
   presenting a partial list as complete.
5. Checking many chats: loop the `--user` form over the chat ids from
   `folders inspect`. There is no folder-wide mode by design — one
   request per chat keeps it read-only and cheap.
6. Typical errors: `exactly one of --chat-id, --chat-name, or --entity
   must be supplied` and `unknown filter '...'` (exit 2); a chat with no
   READ grant exits 3.
