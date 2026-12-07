# Setup and reference

The technical part: what the installer changes, how to connect a project, how merging works, how to remove everything. For the plain-language overview see the [README](../README.md).

## Install

Requirements: `git`, `bash`, `python3` (3.9+). For the merge gate also the GitHub CLI `gh` and `jq`.

Your own state lives in tracked files of the clone (the project table in `AGENTS.md`, `context/registry.json`, `config/readonly-paths.txt`, `LOG.md`, `memory-bank/`). So fork the repo first and clone your fork; then you can commit your changes and still pull updates.

```bash
git clone https://github.com/bohdanilchenko-boop/ai-coding-agents-playbook.git ~/work/harness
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
- **A PR that changes the review rules** (`.claude/approvals.yml` or `.claude/classifiers/`) always needs `OWNER_OK=<N>:<sha>`, whatever the reviewers say.
- **Optional: Claude Approvals as the reviewer.** With `MERGE_CLAUDE_APPROVALS=1` and `MERGE_CLAUDE_APP_ID=<numeric app id>`, a "Claude Approvals" check-run from exactly that app, `success`, on the exact head and completed after the head commit, counts as the independent review. Observe mode (`neutral`) does not count. Off by default.
- **Trust lists** are environment variables. Set them in your shell profile or CI settings, not in a file inside the PR checkout, so a PR cannot edit its own judges.
