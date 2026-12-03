---
name: skill-writer
description: >
  Writes and reviews instructions for a model: agent skills (SKILL.md),
  runtime skills for a small model inside a product, agent briefs, design
  briefs, long prompts for any LLM. Use when the user asks to write, rewrite,
  score or fix a skill, a prompt, a brief, or says "rate this prompt",
  "make it 10 out of 10", "write a skill for …", "write a prompt for …".
  Also use before handing any brief to a
  planner, executor, designer or external model. Produces the text plus
  a score against the ten-point rubric below; refuses to call a prompt
  done below 9.
---

# Skill writer

A skill or prompt is a contract with a reader who has no memory of this chat,
cannot ask you questions, and will do exactly what the text rewards. Every rule
below exists because a real prompt failed without it.

## 1. Before writing: four answers

Write them at the top of your draft, then delete them before delivery.

1. **Job.** One sentence: what the reader must produce, for whom, in what form.
2. **Reader.** Which model and effort (a small fast model for runtime skills, a
   strong model for coding agents, a design model for briefs). A small model
   needs shorter rules and one example per rule. A design model needs numbers
   and data, not adjectives.
3. **Trigger.** The exact user words or situations that must fire the skill.
   They go into `description`, because the description is the only thing the
   router reads.
4. **Done.** How the reader checks its own output before returning it. If you
   cannot write this, you do not understand the task yet.

## 2. The ten-point rubric

Score every draft. One point each. Deliver at 9 or 10; below that, fix first.

| # | Point | Fails when |
|---|---|---|
| 1 | **One job.** The text asks for one deliverable or a staged list with an explicit order to cut from. | "also", "plus", ten screens in one go, no priority. |
| 2 | **Main question named.** The reader knows what the output must answer first. | Only a list of parts, no purpose. |
| 3 | **Decisions before instructions.** Each instruction traces to a product or user decision stated above it. | Rules appear from nowhere; reader argues or guesses. |
| 4 | **Numbers, not adjectives.** Sizes, limits, counts, dates, palette hex. | "calm", "warm", "swiftly", "compact". |
| 5 | **Real data.** Every example value comes from the project or is labelled as a stand-in. | Invented names, invented durations, placeholders in brackets. |
| 6 | **Hard limits of the medium stated.** Platform limits, token caps, tool list, scope rules. | Reader designs what the platform cannot render. |
| 7 | **Not-to-do list.** The five likeliest wrong moves, named. | Reader adds extras nobody asked for, restyles what works, invents features. |
| 8 | **One worked example of the perfect unit.** A row, a message, a function, a reply, shown exactly. | Only prose about the unit. |
| 9 | **Self-check before delivery.** Verifiable tests the reader runs on its own output; each test is yes/no. | "feels joyful", "user wants to open it". |
| 10 | **No internal contradiction.** Every rule agrees with every other rule and with the project canon. | "one click" vs "confirm before every write"; a reference to text that no longer exists. |

How to score honestly: read the draft as the reader, not as the author. For
each point find the sentence that earns it. No sentence, no point.

## 3. Shape of an agent skill (`skills/<name>/SKILL.md`)

```
---
name: <kebab>
description: >
  What it does in one clause, then WHEN: the literal user phrases and
  situations. This block is the trigger; nothing else is read at routing.
---
# Title
## When (two or three lines)
## Do (numbered; each step produces something checkable)
## Don't (the five likeliest wrong moves)
## Example (one input, one good output, one bad output)
```

Under 200 lines. Long references go in sibling files and are named from the
skill with their path. Never paste the whole canon into the skill.

## 4. Shape of a runtime skill for a small model inside a product

The reader is a small model on low or medium effort, mid-conversation, with
many other sections in its prompt. So:

- Frontmatter `name`, `description` (one sentence with the trigger words as
  the person types them, in the person's language).
- Sections in this order: `## When`, `## Do` (3 to 6 steps), `## Don't` (3 to 5),
  `## Example` with one good reply and one bad reply, then `## Check` with
  2 to 4 yes/no items the model runs on its reply (rubric point 9). No other
  sections.
- Anything that must always hold is code, not a skill line (if a test can
  catch it, it is code).
- Pair every skill with an eval case. The skill without the eval case is not
  done.

## 5. Shape of a brief for a planner, executor or designer

1. Status line (project, type, stage, who, next, model).
2. Decisions already made, with dates and who made them.
3. Sources to read, by path, in reading order.
4. The deliverable, as a numbered list in priority order with the sentence
   "if it does not fit, cut from the end".
5. Limits of the medium and the not-to-do list.
6. Data for examples, real or labelled stand-ins.
7. One worked example of the perfect unit.
8. Self-check the reader runs, yes/no items.
9. What to return: shape and length of the report.

## 6. Process

1. Write the four answers (§1).
2. Draft in the right shape (§3, §4 or §5).
3. Score with the rubric (§2). Write the score as a table with the earning
   sentence quoted for each point.
4. Fix every missing point. Re-score.
5. Red-team for ten minutes: read as a lazy reader looking for the cheapest
   way to satisfy the text. Each loophole becomes a Don't line or a test.
6. Deliver the text, the score table, and the two or three choices you made
   that the user might want to overturn.

## 7. Don't

- Don't deliver a prompt scored below 9 because the user is waiting; say the
  score and what is missing instead.
- Don't rate your own prompt without quoting the earning sentence per point.
- Don't write "see above" or "as discussed" in a prompt; the reader has no
  above.
- Don't hide a product decision inside an instruction ("use 30 min") without
  stating the decision and its owner.
- Don't put the trigger only in the body; it must be in `description`.

## Example

User: "write a prompt for the design model to refresh the dashboard".

Bad: a page of adjectives ("calm, warm, not corporate"), ten screens in one
request, numbers with no source, one color used for two different meanings.
Score 6.

Good: decisions first (who decides what), two stages with a cut order,
platform limits in numbers, a real data block, one exact row shown as the
perfect unit, a yes/no self-check, a Don't list, and a request for the
designer's own diff and disagreements. Score 10, with the table attached.
