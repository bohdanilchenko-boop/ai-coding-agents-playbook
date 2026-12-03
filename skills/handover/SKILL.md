---
name: handover
description: >-
  Dump this session for the next chat: rewrite the live project door and append
  one line to the harness log, so a new session does not re-derive closed work.
  Use when the user says "handover", "/handover", "wrap up", "save the state",
  or before ending a long session.
---

# Handover: dump this session for the next chat

Chat is not memory. Rewrite the live door so a new session starts from it.

## Which file

The project door: `NEXT.md` in the project root (template: `~/.harness/templates/NEXT.md`). Do not invent a second door.

## Write

- **Focus:** one line, what is in focus now
- **Landed:** what this session finished (paths inside the repo)
- **Open / blocked:** named gaps, not guesses
- **Next:** the next concrete step and its tier (`~/.harness/rules/workflow.md`); for a large project, the first unblocked slice

If this session's plan lived only in the chat, copy it into the repo (`plans/`) and link that path.

## Also append to the harness log

Add ONE line to the end of `~/.harness/LOG.md`:

```
YYYY-MM-DD HH:MM · <project> · <what happened in this session, one sentence>
```

Doors hold **state** (where we are). The log holds **history** (what happened).
Never rewrite existing log lines; append only. Update `~/.harness/memory-bank/activeContext.md` if the overall focus changed.

## Before you write

If this session changed the harness itself, run:

```bash
bash ~/.harness/scripts/test.sh
```

If it fails, the handover is not valid yet: fix what it names, or say plainly in the door that it is failing and why.

## Done when

The next agent can start from the live door without asking what happened in this chat.

## Stop

Do not start the next task unless the user asks.
