---
name: flow-upkeep
description: >-
  You noticed a clear improvement in the chat (a method, a trap, a cheaper way,
  a corrected mistake): ask in ONE line whether to put it into the flow, and
  where. Use when a session produces a reusable lesson, when the user says
  "update the flow", "update the skill", "write this down", "so it doesn't
  happen again", after a mistake that a rule would have prevented, and always
  when a bug was found by the owner, a tester, a client or production instead
  of our gates ("escaped bug": fix the gate in the same turn, without asking).
  Not for one-off project facts: those go into the project door.
---

# Catching improvements

The point is not to follow the flow blindly. The flow must help you reach goals in a structured way.

## Bottlenecks: change, do not ask

- **Signs of a bottleneck** (any one): the same STOP / HOLD happened twice in a day; the owner was asked more than once a day; a PR waited more than 30 minutes for something that is neither CI nor the owner; agents collided over files, a branch or a port; a low-priority task took longer than a high-priority one the same day; a rule forced work that changed nothing for a human.
- **What to do at once**, in the same turn: name the bottleneck in one line with a number ("3 STOPs in an hour because of …"), change the harness file (`~/.harness/rules/workflow.md`, `skills/*`, `agents/*`) and commit. In the report to the owner: one line "was → became".
- **Do not ask.** Exception: a change that widens the rights of agents or removes a gate on something irreversible (money, legal, people's data, keys). Show its diff and wait for a "yes".
- **Check in a week:** did the bottleneck disappear? If not, remove or rework the rule.

## Escaped bug: fix both the bug and the check

A bug found **not** by our gate (by the owner, a tester, a client, production) is not a one-off bug. It is a hole in verification. In the same turn, without asking:

1. One line: what escaped and who found it.
2. Which gate should have caught it: acceptance criteria, the spec, a CI test, the review, the design check, a skill. Name the file and the line.
3. A change in that gate. Classify first:
   - **Mechanical** (a stable pattern, a forbidden call, an import shape, a file location, a size, a number) → a deterministic check: a linter rule, a pre-commit hook or a CI test in the project, whichever is cheapest in that repo. By default build a check, do not write a sentence.
   - **Judgment** (consistency between files, taste, tone) → a line in a skill or a rule, with evidence.
   - Before a new check, read what the repo already has (`lint` / `check` / `test` scripts, CI). A check that exists but is not wired up or is silently broken is the finding. A repo without any guardrail is a finding of its own.
   - One test before writing: will this happen again in another context? A one-off typo does not become a rule.
4. A `rule:` commit reviewed for contradictions; a line in `~/.harness/LOG.md`: "escaped: … → gate …".

A bug caught by our own gate (review HOLD, red CI) means the system worked. Do not change the harness.

## When it fires

One of three is enough:

1. **A method turned out cheaper than the obvious one.** Not "it worked" but "it worked ten times cheaper than what I was about to do".
2. **A trap with a price.** It cost time or produced a false conclusion. Especially when a tool returned "success" and there was no result.
3. **The human corrected the way you work**, not your answer.

It does not fire on project facts, numbers, the client's decisions. Those are state: they belong in the door and in `LOG.md`.

## What to do

Ask in **one line**, not a paragraph, and at once, not at the end of the session:

```
Put this into the flow? → rules/<file>.md   (trap)
```

| Type | Where |
|---|---|
| A tool trap (an API lies or silently ignores) | `rules/<domain>-traps.md` |
| Order of actions, a gate, a cheaper sequence | `rules/workflow.md` (the single source of process); a domain step goes into the flow skill (`product-flow`, `design-flow`) |
| A rule for a specific kind of work | the skill for that kind of work |
| The state of a specific project | the project door + `LOG.md` |

## Form of a record

A rule without evidence is an opinion. Every record carries: **what happened · date · what proves it**. One paragraph, not an essay.

## Limits

- Ask, do not write, when the change widens the rights of agents, removes a gate or touches something irreversible: show the diff and get an explicit "yes".
- One question at a time.
- The harness is a git repo: after a record show `git diff --stat`, so a rollback is one command.
