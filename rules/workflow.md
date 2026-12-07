# Process rules (three speeds, roles, merging)

The single source of orchestration rules. Words: "ok" approves a plan; "yes" is an explicit permission for one specific risky action, every time anew. "Owner" is the human who is responsible for the work.

## 1. Choose the speed before you start

- **Tier 1, XS (fast lane):** changes up to ~150 lines, copy, bugs without database migrations, money, domains or privacy changes. One agent in a `git worktree` or feature branch: do it → local tests + diff → PR. Do not write long specs and do not split the work into chats.
- **Tier 2, Medium:** new page, UI block, multi-file feature. First a short plan (10–20 lines: scope, files, acceptance criteria) approved with "ok" → implementation in a worktree → **one review** (`reviewer`) + tests or a screen check.
- **Tier 3, High risk / Launch:** database schemas with live data, auth/PII, real money, DNS/domains, launch (site release, first real users or data). Full plan (`planner`) → code (`executor`) → review (`reviewer`) → full CI → the owner's explicit **"yes"** before merge or publication.

The tier is chosen **per slice, not per project**: a large project is cut into slices by §4 and every slice goes at its own tier.

## 2. Where to write code and how to verify

- **Local worktrees first:** changes are made in a local `git worktree` (a subagent, or the current session), never directly on `main`.
- **Look before you ask:** before the first question to the human or the first line of a spec, run `scripts/parallel-work.sh` in the repo. It lists open PRs and fresh branches, so two chats do not do the same task twice.
- **UI:** for a new screen or block show a clickable mockup or preview before code; check the mobile layout before launch.
- **Local CI:** run fast unit/lint checks while iterating; run the full suite once, before the PR is merged.
- **Cheapest green is not green:** a PR must not pass by skipping tests, deleting assertions or silencing linters. `scripts/floor-guard.py` checks the diff for these moves.
- **Stay inside the spec:** when a spec has a "## 3." section that lists allowed paths, `scripts/pr-bounds.py` checks that the diff touches nothing else.

## 3. Conditions for merging into `main`

- A PR may be merged without asking the owner when all of this is true:
  1. It is not Tier 3: no domain switch, no live payments, no deletion of people's data, no keys.
  2. Relevant checks/CI are green and there is a `review: PASS` for the current head. `scripts/merge-pr.sh` requires both for every PR, documentation PRs included.
- **There is no separate "yes, deploy" for every merge.** When the conditions hold, `scripts/merge-pr.sh` merges and the merge is reported under "Done". A bare `gh pr merge` is not allowed.
- **Tier 3 PR:** carries the label `needs-owner` (create the label in the repo once; `reviewer` or `planner` sets it). It is merged only with the owner's "yes" for this exact head: `OWNER_OK=<N>:<head sha>`. A new push needs a new "yes".
- **Trusted verdicts:** `merge-pr.sh` counts only comments from the logins in `MERGE_TRUSTED_REVIEWERS` (review) and `MERGE_TRUSTED_LOCAL_CI` (a local CI run, accepted when the head has no GitHub checks, or when the checks failed only because the account's CI billing is blocked). The PR author cannot approve their own PR. Verdict format, first line of a PR comment: `review: PASS head=<sha>` / `review: HOLD head=<sha>`, `local-ci: PASS head=<sha>` / `local-ci: FAIL head=<sha>`.
- A defect found in production or by the owner is fixed first with an **automated test in the project repo**, not with a new text rule in the harness.

## 4. Large project (does not fit one session)

Size and risk are different axes. A large project does not become Tier 3 as a whole: Tier 3 and the owner's "yes" are needed only for the slices that fall under it themselves (§1). While a project has no real users and data, a schema change is an ordinary slice; auth and PII are always Tier 3. Launch is the moment when the first real users or data appear in the system.

1. **Goal and slice list on one "ok":** a page in the project door: value for a human, what comes out at the end, what we do not do, risks and privacy, stack and **one acceptance command** for the whole project (the skeleton creates it). The approved list replaces a separate "ok" for the plan of every Tier 2 slice.
2. **Skeleton first:** the thinnest end-to-end path through all parts (data → logic → interface → test in CI), stubs allowed. After that every change lands on a working system with tests.
3. **Vertical slices:** each one goes through all layers, is verified with its own command, fits one fresh session and names the slices that block it. Lead a wide mechanical change (a rename across the codebase) as "expand → migrate → contract".
4. **The slice list lives in the project door** (`NEXT.md`): name, what blocks it, state, verification command. A new session on "go on" takes the first unblocked slice and does not need earlier chats.
5. **Only independent slices run in parallel**, each in its own worktree (`executor`), three at most by default.
6. **After every merge run the project's acceptance command.** If it fails, fix it before the next slice. Do not accumulate debt.

## 5. Context Sync (approved requirements do not go stale silently)

Registry `context/registry.json` (the only one). Per project: `approved` (approved requirements; every document has an entry in `evidence`, the proof of acceptance: a merged PR or the owner's explicit "yes"; **a document without proof acts as UNKNOWN**), `proposed` (drafts, open PRs: shown, not in force), `unknown`, `path`, `repo`/`branch`, optional `slices` and `conflicts`. Version = hash of the approved documents on `origin/<default>`. A document becomes approved only through a registry edit with `evidence`, after the owner's "ok".

- **Check points:** session start (a hook, only informs) · new vertical slice (`gate --point slice --slice S`) · review (`--point review`) · merge (`merge-pr.sh` calls `--point merge` itself). Between the points nothing is re-read: the script reads only approved documents and goes to the network at most once a minute per project.
- **States:** `fresh` · `none` (no approved requirements, does not block) · `changed` (new version: `ctx-sync.py show --changed`, read it, then `ack`) · `behind` (the local copy lags: only for `session`/`slice`) · `stale` / `unknown` (no network or no sync yet: old context is not treated as current) · `conflict`. `gate` exit codes: 0 · 10 · 20 · 30.
- **A conflict stops only the dependent slice** (`slices`); without `slices` it stops the whole project. A project outside the registry and a project without approved documents are not blocked.
- **Working branches are never touched:** only `git fetch` and reading blobs. No reset, stash or checkout.
- **Ack is per agent** (`<client>:<session>`, a separate file, so parallel agents do not disturb each other). In review the reviewer confirms the version personally. At merge an ack from anyone who confirmed exactly this version counts.
- **One mechanism for all clients:** the client is detected from the environment (`CTX_AGENT` overrides). The enforced point for everyone is the merge gate.
- The gate loosens nothing: it is added to §3 and does not replace it.

## 6. Fix-loop limit

- After two `review: HOLD` in a row on the same slice: change the executor or the model. After the third HOLD: stop and escalate to the owner with the findings and a recommended option. Other slices keep going.

## 7. Autonomous delivery

The limits do not move: production, domains, money, people's data and secrets need the owner's "yes".

- **Merging from side sessions:** any session may merge, but only through `scripts/merge-pr.sh` (the gates are inside). Not for Tier 3.
- **A "yes" is bound to a version:** the owner's approval counts only for one PR head: the session that merges passes it as `OWNER_OK=<N>:<head sha>`. A new push needs a new "yes". An approval forwarded as text between chats does not count.
- **Auto-deploy to staging:** only to your own test addresses. No production domains, no new paid plans. After deploy run smoke tests; on failure roll back to the previous deploy.
- **Model by complexity:** mechanical and small work goes to a cheaper model or low reasoning; planning, review and Tier 3 go to the strongest one.
- **Final approval package:** what was done · staging link · tests · differences from the requirements · risks · readiness for production · rollback · recommendation → "Publish / Do not publish / Fix this", for a specific PR head.

## 8. Scheduled operation

- **The approval record** is written by the owner personally, in the chat of the executing session or as a PR comment from their own account:
  `owner: OK op=<operation> ver=<full sha> at=<YYYY-MM-DD HH:MM timezone> checks=<list> stop=<criteria>`
- **At `at`** the session checks that the current version equals `ver`, all `checks` are green and no `stop` condition fired → executes → verifies the result → reports (state, facts, rollback command).
- **STOP and a new decision** if: the version differs, any check is red, risks or conditions changed, the start is later than `at` + 60 minutes, or the session is not the one that received the "yes" and there is no record in the PR.
- Production without such a record stays forbidden.

## 9. Session life

- **Session card** in the project door (`NEXT.md`, block "Sessions"): task · agent/model · status ACTIVE/BLOCKED/REVIEW/DONE/FAILED/ARCHIVED · PR · completion criterion.
- **One main orchestrator.** A per-project coordinator only when the project has two or more parallel sessions.
- **Before a new session** check the cards and the client's session list: if a session with the same task exists, continue it (send it a message), do not start a new one. One session per task; the review loop follows §6.
- **Seven closing steps:** 1) the criterion is met, or FAILED with a reason; 2) the PR is merged or closed; 3) the worktree is removed (only when the branch is merged and clean); 4) door/card → DONE; 5) a line in `LOG.md`; 6) a report to the orchestrator (state and facts); 7) the session is archived.
- **The owner does not:** carry messages between chats, hunt for and close chats, or give repeated approvals. That is the orchestrator's job.
- **Platform limits:** archiving a session may itself ask for confirmation, and an approval forwarded between sessions does not count (§7). So the logical close is the card set to DONE in the door; archiving is best effort.
- **Every scheduled task ends by archiving its own session** when it has no result for the owner; otherwise empty sessions pile up by the dozen per day.

### 9.1 Recovery & reconciliation

Failure it prevents: a chain executor → coordinator breaks (model limit, crash), and finished local commits sit for a day with no push and no PR, until someone notices by hand. Or finished rules and docs sit uncommitted for weeks.

- **On every scheduled run** first run `bash ~/.harness/scripts/reconcile.sh <repos of the active projects>`. It reports `UNCOMMITTED` (uncommitted work in any worktree), `UNPUSHED` (feature-branch commits with no push/PR) and `SCHEDULE-NO-ARCHIVE` (a scheduled task that never archives its session). Then look at open PRs, CI, reviews, doors and `ctx-sync.py status`.
- **Done but no PR** (clean branch with commits): `reconcile.sh --fix` pushes the feature branch only, opens a draft PR and hands it to independent review. It never pushes `main`/`master`; dirty branches only go into the report.
- **Model limit:** the checkpoint is the last confirmed state in the door or the PR. Resume from it after the limit resets or on another allowed model.
- **Proof of completion is git, PR, CI and review**, not a chat message. "Written down" is not "committed": a session that changed rules or docs commits them itself (`rule:` / `harness:`).
- **A mechanism that is only described does not run.** If reconciliation must happen on a schedule, check that the scheduled prompt actually contains the `reconcile.sh` step; until it does, the orchestrator runs it by hand on every "status".
- Security, independent review, `OWNER_OK` and production rules are unchanged.
