---
name: product-flow
description: >-
  Lightweight flow for products: an app, a bot, an API, analytics. Use when the
  user asks for a brief/BRD, a roadmap, epics and stories, "plan this feature",
  or starts a new product feature. Not for one standalone screen (`design-flow`).
---

# Product flow

Works on the 3-speed workflow (`~/.harness/rules/workflow.md`) instead of a mandatory long spec and ceremony for every small thing.

## Adapt to complexity
- **Tier 1 (XS: a bug or a local change up to ~150 lines):** no brief and no separate spec. The agent fixes it in a worktree, adds a regression test, runs local tests and opens a PR.
- **Tier 2 (Medium: a feature or a new screen):** a short story with clear acceptance criteria (`Given / When / Then`, functional and non-functional requirements with measurable numbers; a mockup by `design-flow` when there is UI) → implementation in a worktree → `review: PASS` + tests.
- **A large epic or a new product** is not Tier 3 as a whole: it is cut into slices by `~/.harness/rules/workflow.md` §4 and every slice goes at its own tier.
- **Tier 3 (database with live data, auth, privacy/PII, real money, launch and store release):**
  1. **Research and brief (`planner` / `researcher`):** user value, competitors, business rules, privacy, risks → **the owner's "yes"**.
  2. **Backlog and technical contract:** epics/stories with acceptance criteria and regression boundaries, a short prototype or mockup when needed → **the owner's "yes" on the mockup and on money**.
  3. **Code and review:** implementation (`executor`) in a worktree → tests and local CI → `review: PASS`.
  4. **Release:** the live deploy is verified with a command, `NEXT.md` is updated.

## Product invariants
- **Value and simplicity:** every story starts with the benefit for a person. A new screen goes into its own module and does not bloat the shared frame.
- **Multi-user privacy:** data is keyed by the person's ID. Private messages are not read. Logs carry only impersonal codes.
- **Complaints and regression:** a bug found by the owner, a tester or a user is written down in the project's feedback log (for example `docs/product/FEEDBACK.md`) and closed with an automated test.
- **UI:** on interface changes check the match with the approved mockup on a phone width (375px) in light and dark themes.
- **Merging:** only through `~/.harness/scripts/merge-pr.sh`. A Tier 3 PR carries the label `needs-owner` and waits for `OWNER_OK=<N>:<head sha>`.
