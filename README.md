# Harness

A small, file-based process for working with AI coding agents (Codex, Claude Code, Cursor, or anything else that reads `AGENTS.md`) so that they move fast on small things, slow down on risky ones, and never touch what they must not.

No server, no database, no framework. Markdown rules, a few shell and Python scripts, and git.

[Українською](README.uk.md)

## Why

Agents are good at writing code and bad at knowing when to stop. Without a process you get one of two failures: every typo goes through a ten-page spec, or a migration on live data is merged because the tests were green. This harness gives the agent one page of rules that scale with risk, and gives you scripts that enforce the parts that must not depend on the agent's good behavior.

## What is inside

| Part | Where | What it does |
|---|---|---|
| The canon | [`AGENTS.md`](AGENTS.md) | One page every agent reads first: three speeds, four roles, hard rules, report format |
| Process rules | [`rules/workflow.md`](rules/workflow.md) | When to plan, when to review, when a human must say "yes", how large projects are cut into slices |
| Roles | [`agents/`](agents) | `researcher`, `planner`, `executor`, `reviewer`: who may do what |
| Skills | [`skills/`](skills) | `harness` (orchestrator), `product-flow`, `design-flow`, `flow-upkeep`, `handover`, `status`, `verification-before-completion`, `skill-writer` |
| Guard hook | [`scripts/hooks/pre-tool-guard.sh`](scripts/hooks/pre-tool-guard.sh) | Blocks the agent from reading secrets, pushing to `main`, force-pushing, and changing read-only folders |
| Merge gate | [`scripts/merge-pr.sh`](scripts/merge-pr.sh) | Merges a PR only with green checks, an independent review verdict for the exact head commit, and the owner's approval for risky PRs |
| Context Sync | [`scripts/ctx-sync.py`](scripts/ctx-sync.py) | Agents cannot work from a stale copy of the approved requirements without noticing |
| Diff checks | [`scripts/floor-guard.py`](scripts/floor-guard.py), [`scripts/pr-bounds.py`](scripts/pr-bounds.py) | Catch "green by skipping tests" and changes outside the agreed files |
| Project door | [`templates/NEXT.md`](templates/NEXT.md) | One state file per project, so a new chat starts where the last one stopped |

## The idea in one minute

**Three speeds.** Risk decides the process, not size.

| Tier | Example | Process |
|---|---|---|
| 1. Fast | typo, small bug, config | one agent, tests, PR |
| 2. Standard | new feature, page, API | short plan → code → one independent review |
| 3. Risk | live data, auth, money, domains, launch | plan → code → review → full CI → your explicit "yes" |

**Four roles.** Researcher gathers facts. Planner writes the plan. Executor writes code in an isolated worktree. Reviewer returns `PASS` or `HOLD` for an exact commit. The author of a change never reviews it.

**Doors, not chat history.** Every project keeps its state in one file, `NEXT.md`. You say "go on" and a fresh session takes the next unblocked step from the door.

**A few words from you.** "ok" approves a plan. "yes" allows one risky action, each time anew. "go on" takes the next step, "status" only reports. Everything else the agents do themselves and report in three blocks: Done · In progress · Needed from you.

**Rules that matter are scripts.** An agent can forget a sentence in a prompt. It cannot forget a hook that exits with code 2.

## Install

Requirements: `git`, `bash`, `python3` (3.9+). For the merge gate also the GitHub CLI `gh` and `jq`.

Your own state lives in tracked files of the clone (the project table in `AGENTS.md`, `context/registry.json`, `config/readonly-paths.txt`, `LOG.md`, `memory-bank/`). So fork the repo first and clone your fork; then you can commit your changes and still pull updates.

```bash
git clone https://github.com/bohdanilchenko-boop/agent-harness.git ~/work/harness
```

```bash
bash ~/work/harness/scripts/bootstrap.sh --dry-run
```

```bash
bash ~/work/harness/scripts/bootstrap.sh
```

The first command shows what would change. The second does it:

- creates the symlink `~/.harness` → your clone (all docs refer to this path);
- **Codex:** links `~/.codex/AGENTS.md`, links the skills into `~/.agents/skills/`, installs the guard into `~/.codex/hooks.json`. Then open Settings → Hooks (or `/hooks`) in Codex, review the new hook and trust it;
- **Claude Code** (if installed): links skills and roles into `~/.claude/`, adds the hooks to `~/.claude/settings.json`;
- **Cursor** (if installed): adds the guard to `~/.cursor/hooks.json`.

What it does to files you already have:

- an existing `~/.codex/AGENTS.md` is moved to `AGENTS.md.before-harness` (your global Codex instructions stop applying until you merge them back);
- `~/.codex/hooks.json`, `~/.claude/settings.json` and `~/.cursor/hooks.json` are edited in place: only the harness hook entries are added, and a one-time copy `*.before-harness` is kept;
- a skill or role name that is already taken in your client is skipped and reported, never replaced.

Running it again is safe. For Claude Code add one line to `~/.claude/CLAUDE.md` yourself: `@~/.harness/AGENTS.md`.

**The guard is global.** After installation it checks every agent session in every repo on this machine, not only your harness projects. It will refuse, for example, a command that reads a dot-env file or pushes from `main`. That is the point, but you should know it.

If you move the clone, run `bootstrap.sh` again from the new place (Cursor stores the absolute path of the guard and denies tool calls when the script is missing).

Check the installation:

```bash
bash ~/.harness/scripts/test.sh
```

This runs the harness's own tests. To see that a client picked the guard up, ask the agent to print a dot-env file: it must be refused.

**Uninstall:** remove the symlink `~/.harness`, the harness links in `~/.agents/skills/`, `~/.claude/skills/` and `~/.claude/agents/`, the link `~/.codex/AGENTS.md` and the file `~/.codex/hooks/harness-pre-tool-guard.sh`; then delete the entries that mention `harness` or `ctx-sync.py` from `~/.codex/hooks.json`, `~/.claude/settings.json` and `~/.cursor/hooks.json` (or restore the `*.before-harness` copies).

Client integrations change between versions. The hook and skill locations here were verified in late 2026; if your client ignores them, check its current documentation and adjust `scripts/bootstrap.sh`.

## First project

1. Copy `templates/NEXT.md` into the root of your project repo and fill in **Focus**, the goal and the first steps.
2. Add the project to the table in `AGENTS.md`.
3. Protect `main`: `ln -s ~/.harness/scripts/hooks/pre-push-no-main <repo>/.git/hooks/pre-push` (if the repo already has a pre-push hook, call the script from it instead).
4. Open the agent in the repo and say "go on".

Optional:

- Folders the agent may read but never change (raw client data, exports): add them to `config/readonly-paths.txt`.
- Approved requirements that must not go stale: register the project in `context/registry.json` (format: `rules/workflow.md` §5; `path` is relative to the folder that contains your clone, so keep projects next to it or use absolute paths).

## Merging

```bash
MERGE_TRUSTED_REVIEWERS=reviewer-login bash ~/.harness/scripts/merge-pr.sh owner/repo 42 <head-sha>
```

The script merges only when all of this holds for the exact head commit:

- GitHub checks are green (or a trusted `local-ci: PASS head=<sha>` comment exists when there are no checks);
- a trusted reviewer, not the PR author, left a comment starting with `review: PASS head=<sha>`;
- the approved requirements of the project are current (Context Sync);
- for a PR labeled `needs-owner`: you passed `OWNER_OK=<N>:<sha>`.

Things to set up once:

- **A second GitHub login for review.** The gate ignores verdicts from the PR author, so the reviewer agent must comment from another account (a bot or machine user with access to the repo). List that login in `MERGE_TRUSTED_REVIEWERS`. With a single account the gate will never pass; that is deliberate.
- **The verdict** is an ordinary PR comment whose first line is `review: PASS head=<sha>`. The reviewer agent posts it with `gh pr comment`.
- **The label `needs-owner`** must exist in the repo before agents can put it on a risky PR.
- **Trust lists** are environment variables. Set them in your shell profile or CI settings, not in a file inside the PR checkout, so a PR cannot edit its own judges.

## Make it yours

This is a starting point, not a framework. Fork it and change the rules: the whole process is `AGENTS.md` and `rules/workflow.md`. The skill `flow-upkeep` describes how the harness is meant to evolve: when a bug escapes your gates, you fix the bug and the gate in the same turn.

Keep one habit: a rule that protects something irreversible (money, people's data, production) should be a script with a test, not a sentence.

## Honest limits

- The guard hook is a seat belt, not a sandbox. It blocks the common ways an agent reaches secrets or `main`; it is not a security boundary against a determined attacker. Keep real secrets out of the agent's reach.
- `OWNER_OK` is an environment variable: it records your "yes", it does not prove it. An agent that ignores the rules could set it. Keep branch protection on for repos where that matters.
- The merge gate works with GitHub pull requests.
- Built and used daily by one person with several agents in parallel. It is opinionated; take what helps.

## Credits

- `skills/verification-before-completion` comes from [obra/superpowers](https://github.com/obra/superpowers) (MIT, Copyright (c) 2025 Jesse Vincent).
- The move set in `scripts/floor-guard.py` is based on [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (MIT, Copyright (c) 2025 Addy Osmani).

Their license notices are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## License

[MIT](LICENSE). A gift to the community: use it, change it, share it.
