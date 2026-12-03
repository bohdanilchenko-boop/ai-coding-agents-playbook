---
name: status
description: >-
  Answer "where are we" from files, not from memory of the chat. Use when the
  user says "status", "/status", "where are we", "what's the state". Only
  reports; never starts work.
---

# Status: where we stopped

Do not retell the chat. Do not guess. Run the command and report from its output.

## Do

```bash
bash ~/.harness/scripts/status.sh
```

If the user named a project, pass its folder: `bash ~/.harness/scripts/status.sh <project-dir>`.

## Report

Short and in product language (no technical noise, ids or hashes), three blocks:

- **Done** (what is ready)
- **In progress** (what is moving now; state and facts)
- **Needed from you** (one concrete decision, or "nothing needed")

Then, only on request: what is next, blockers, a working link.

## Do not

- Do not start work. Status is only the answer to "where are we".
- Do not grep the disk. If the script gave no answer, say so plainly.
- Do not retell yesterday's chat.
