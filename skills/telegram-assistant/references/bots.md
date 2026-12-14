# `bots` — extraction rules and scenarios

Part of the telegram-assistant skill: the confirmation policy, the 11-step
algorithm, protected accounts, `/tmp` rules and the shared `--entity` /
`telegram.access` rules in [SKILL.md](../SKILL.md) apply to every command here.

## Extraction and flag rules

#### `bots` / `add`

- Extract: `--bot <ref>` (bot `@username` or numeric id; verified `is_bot=true`),
  chat reference (`--chat-id` / `--chat-name` / `--entity`), optional
  `--start-param <payload>` (uses `messages.StartBotRequest` instead of plain
  `channels.InviteToChannelRequest`), optional `--as-admin` with granular
  `ChatAdminRights` booleans (`--change-info`/`--no-change-info`,
  `--post-messages`/`--no-post-messages`, `--edit-messages`/`--no-edit-messages`,
  `--delete-messages`/`--no-delete-messages`, `--ban-users`/`--no-ban-users`,
  `--invite-users`/`--no-invite-users`, `--pin-messages`/`--no-pin-messages`,
  `--manage-topics`/`--no-manage-topics`, `--manage-call`/`--no-manage-call`,
  `--add-admins`/`--no-add-admins`, `--anonymous`/`--no-anonymous`,
  `--other`/`--no-other`), optional `--rank`, optional
  `--invite-only`/`--no-invite-only`.
- Required flags: `--bot` and exactly one chat reference.
- From config: `--folder-name` default when resolving `--chat-name`.
- Temp file: no.
- Automation: none — WRITE-gated. Verifies that the target entity is a bot
  (`is_bot=True`) before adding it, then optionally promotes it with the
  exact requested admin rights. Run `--dry-run` first and show the rights
  matrix if `--as-admin` is requested.
- Confirmation: required (bucket 2).
- Typical errors: target entity is not a bot, `access denied ...` (exit 3),
  `MemberPrivacyError` (bot disallows group joins), caller lacks `add_admins`
  when `--as-admin` is set, `PeerFloodAccountError`.

#### `bots` / `bind`

- Extract: `--command <slash_command>` (e.g. `/task 123456`), chat reference
  (`--chat-id` / `--chat-name` / `--entity`), optional topic reference
  (`--topic-id` or `--topic-name`), optional `--bot <ref>` (filter replies to
  this bot), optional `--wait-seconds`, optional `--cleanup` (delete the
  command and bot reply afterwards), `--cleanup-delay`, `--cleanup-jitter`.
- Required flags: `--command` and exactly one chat reference.
- From config: `--folder-name` default when resolving `--chat-name`.
- Temp file: no.
- Automation: none — WRITE-gated. Sends the slash command into the chat or
  forum topic, waits for the bot reply, inspects it for error markers, and
  optionally cleans up service messages when `--cleanup` is set. Run
  `--dry-run` first.
- Confirmation: required (bucket 2).
- Typical errors: `access denied ...` (exit 3), `TopicNotFoundError` /
  `AmbiguousTopicNameError`, bot did not reply within `--wait-seconds`,
  bot returned an error reply.


## Scenarios

### `bots add`

Request: «Добавь @planfix_bot в чат Клиент / проект админом с правами на топики и приглашения.»

1. Resource/action: `bots` / `add`.
2. Dry-run:

   ```bash
   telegram-assistant bots add \
     --bot @planfix_bot \
     --chat-name "Клиент / проект" \
     --as-admin \
     --manage-topics \
     --invite-users \
     --no-add-admins \
     --rank "bot" \
     --dry-run
   ```

3. Show the resolved chat, bot identity, and requested admin rights.
4. Wait for explicit confirmation, then re-run without `--dry-run`.

### `bots bind`

Request: «Привяжи топик "Документы" в чате Клиент / проект к задаче 123456 через @planfix_bot и убери сервисные сообщения.»

1. Resource/action: `bots` / `bind`.
2. Dry-run:

   ```bash
   telegram-assistant bots bind \
     --chat-name "Клиент / проект" \
     --topic-name "Документы" \
     --bot @planfix_bot \
     --command "/task 123456" \
     --cleanup \
     --dry-run
   ```

3. Show the resolved chat, topic, command, and cleanup settings.
4. Wait for explicit confirmation, then re-run without `--dry-run`.
