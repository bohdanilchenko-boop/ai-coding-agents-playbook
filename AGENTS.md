# Harness: the canon for agents

Entry point for Codex, Claude Code, Cursor and any other agent that reads `AGENTS.md`. The harness lives at `~/.harness` (a symlink to your clone of this repo, created by `scripts/bootstrap.sh`).
Paths in this file are relative to `~/.harness`.
Read first: `~/.harness/memory-bank/activeContext.md` (overall state) and **only the door** of the project you work on.

## Three speeds of work

Full details and merge conditions: [`rules/workflow.md`](rules/workflow.md).

| Tier | When | Flow and roles | Gate |
|---|---|---|---|
| **1. Fast (XS)** | Small fix, copy, config (up to ~150 lines; no database, money, domains or production deploy) | **One agent** in a `git worktree` or branch: read → fix → tests/lint → PR. No spec, no splitting into chats | Local tests + diff |
| **2. Standard (Medium)** | New feature, page, screen, API | Short plan (10–20 lines) approved with "ok" → implementation in a worktree (`executor`) → **one review** (`reviewer`) | Tests + UI check + `review: PASS` |
| **3. Risk / Launch** | Database with live data, auth, PII/privacy, real money, DNS/domains, launch | `planner` + `executor` + `reviewer` in isolated worktrees + full CI | `review: PASS` + CI + **the owner's explicit "yes"** |

**Large project** (does not fit one session): the tier is chosen per slice, not per project. One-page goal → walking skeleton → vertical slices listed in the project door → independent slices in parallel. Details: `rules/workflow.md` §4.

**Changes to the harness itself:** same tiers. A verified change (`bash scripts/test.sh` is green) is committed as `harness:` or `rule:`. Ask first only when a change widens agent permissions or removes a gate.

**Four roles** (`agents/*.md`): `researcher` (search, measurements, drafts) · `planner` (architecture, specs, mockups) · `executor` (code, build) · `reviewer` (diff, security, tests, UI). A client without subagents plays the role itself: it reads the role file and stays inside its limits.

**Autonomy before asking the owner:** check, in order: (1) can I do it myself; (2) with the browser, terminal, MCP or an API; (3) with another agent; (4) is a human really needed. Technical setup, installs, configs, registering already-approved integrations, coordinating agents and diagnostics are the agent's job. A refusal from the guard hook or a permission classifier is not a reason to hand the whole task back: take it to the last step, then ask for one concrete action (a sign-in, a secret typed into an already-open field, a "yes"). Telling the owner "run / open / paste this" instead of doing it is a violation. Never work around the guard.

**Words the owner uses:** "ok" approves a plan. "yes" allows exactly one risky action, every time anew. "go on" means: take the next step from the project door. "status" means: answer where we are, start nothing.

## Projects and doors

Every project has a **door**: one state file in the repo root, `NEXT.md` (template: `templates/NEXT.md`). An agent reads the door of its own project, not the whole disk.

Pause flag: a capital word (`PAUSE`, `PAUSED`, `STOP`, `BLOCKED`, `ON HOLD`) in the first `**Focus:**` line of the door. Check: `bash ~/.harness/scripts/pause-flag.sh <repo-dir>`. Never start work around a pause without a "yes".

| Project | Path | Door |
|---|---|---|
| _(add your first project)_ | | `NEXT.md` |

## Hard rules

They apply everywhere, together with the Tier 3 gate and the merge conditions in `rules/workflow.md`. A project may tighten them, never loosen them. Otherwise the project's own rules (`AGENTS.md` in its repo) win over this file.

- **Keys and secrets:** never read, pass or print them. Commands that touch secrets or money are run only by a human, after an explicit "yes".
- **No direct `push` to `main` of a project:** branch and PR only. Read-only folders are listed in `config/readonly-paths.txt`. Both are enforced by the hook `scripts/hooks/pre-tool-guard.sh`. Never work around a refusal from the hook; report it.
- **Privacy:** never read or retell people's private messages. Diagnose with impersonal logs and code only.
- **External writes:** issue tracker, wiki, site publishing, domains, money, deleting people's data: **only after an explicit "yes"** in the chat.
- **Evidence before "done":** every "works / passed / merged" rests on fresh command output from this turn (skill `verification-before-completion`).
- **Talking to the owner:** a status is 2–3 sentences, with no process, branches, SHAs, worktrees or commands; if nothing is needed from the owner, keep working without messages; details live in GitHub, a full report only on request. Task message: **Done / Next / Needed from you** (a decision or "nothing"). Acceptance: **What is ready / Where to look / Recommendation** (publish / do not publish). Portfolio: 1–2 lines per project. Plain product language, live links, no hashes, ids or file names.

**Context Sync:** `python3 ~/.harness/scripts/ctx-sync.py check`; before a slice run `gate`. Anything but `fresh` means the context is not current (`rules/workflow.md` §5).

## End of session

- Whatever matters for future sessions goes into the project door or the relevant skill. Chat is not memory.
- Skill `handover`: update the door of the active project and `memory-bank/activeContext.md`, append one line to `LOG.md`.
