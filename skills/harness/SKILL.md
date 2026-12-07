---
name: harness
description: >-
  Orchestrator: reads the live project door, classifies work into the 3-speed
  workflow (XS / Medium / High-Risk), and routes to a domain flow or to one of
  the 4 roles (researcher, planner, executor, reviewer). Use when the user says
  "go on", "what's next", "status", "where are we", "workflow", or starts work
  without naming a stage. For product features use `product-flow`; for screens
  and pages use `design-flow`.
---

# Harness (orchestrator)

The main session coordinates. It does not pull other projects' files or rules into its context.

## 1. Entry and choice of speed
1. Read `~/.harness/memory-bank/activeContext.md` and **only the door** of the target project (`NEXT.md`).
2. If the first `**Focus:**` line carries `PAUSED` / `STOP` / `BLOCKED` / `ON HOLD`: say the reason and the date in your first line, and do not start work around the pause without a "yes".
3. Run `~/.harness/scripts/parallel-work.sh` in the project repo. If it reports open PRs or fresh branches, read them before your first question or the first line of a plan.
4. Choose the tier from the "Three speeds" table in `AGENTS.md`. Merge conditions and details: `~/.harness/rules/workflow.md`. Do not restate the tiers here: the rule lives in one place.
   - Tier 1 is led by one agent (`executor`, or you in a worktree). Products and screens have their own steps in `product-flow` and `design-flow`.
   - **A large project** (does not fit one session) is not Tier 3 as a whole. Cut it into slices by `workflow.md` §4. If the door already lists slices, take the first unblocked one and lead it at its own tier.

## 2. Cheap check first, live truth always
- Before an API call or a deep audit, look at the live result a human sees (the open page, a screenshot, the output of a command).
- Back every status and fact with real command output or a file, not with a date in an old document.

## 3. Roles
- Delegate by role file: `~/.harness/agents/<role>.md`. A client with subagents starts one with that file as its instructions. A client without subagents reads the file and plays the role itself, one role at a time.
- The author of a change never reviews it. Review is a separate agent or session.

## 4. Report to the owner
- Format: "Talking to the owner" in the "Hard rules" of `AGENTS.md`: a status of 2–3 sentences; **Done / Next / Needed from you**; acceptance as **What is ready / Where to look / Recommendation**; if nothing is needed, keep working silently.
- If a "yes" is needed: name the link or action and the exact line the owner should answer with.
