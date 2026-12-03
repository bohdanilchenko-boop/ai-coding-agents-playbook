---
name: design-flow
description: >-
  Lightweight design flow for a screen, a block, an app or a site page: from
  references and a clickable mockup for approval to code, a visual check and a
  review. Use when the user asks to design, redesign, "show me the design", or
  before building a new screen or page.
---

# Design flow

Focus on a fast visual result. No mandatory multi-agent persona simulations by default.

## Steps
1. **Context and baseline:**
   - Check open PRs (`~/.harness/scripts/parallel-work.sh`) so you do not compare against an old mockup.
   - If an art direction is already approved: refine, do not redesign. Fix the baseline and the allowed differences. Do not replace the brand with a template.
   - Check the owner's references (mood, examples they like) and the rule "one screen = one main action".
2. **Against generic "AI look" (mandatory for sites and large redesigns):**
   - First show 2–3 **different** art directions (reference images, typeface, texture, motion). The owner picks one. Only then build the mockup.
   - Avoid: cheap gradients, a grid of identical cards, everything centered, one default font everywhere, stock icons instead of real objects, a flat white background without texture or photos.
   - Require: real photos or real product UI, an entrance animation for the hero plus one or two "moments" per page, hover/press micro-interactions.
3. **Clickable mockup:**
   - Show "now" on the left (if it exists) and "after" on the right, on realistic but clearly invented data.
   - Calm neutral colors plus one accent.
   - Check that the fonts support every language of the product before layout starts.
   - Client projects and large redesigns wait for **the owner's "yes" on the mockup** before code. If the owner says "looks cheap / I don't like it": ask one compact list of up to 5 clarifying questions with options.
   - *Optional:* a run of 2–3 UX agents or a deep audit only for large launches and redesigns, not for every card.
4. **Short contract of numbers + code in a worktree:**
   - Fix the palette, fonts, breakpoints (at least a 375px phone; for a new site add tablet and desktop 768/1024/1440) and component states.
   - Build it in a `git worktree` (`executor`), take screenshots and check for overflow.
5. **Visual review (`reviewer`):**
   - Compare the live build with the approved mockup (mobile + desktop, light/dark themes, contrast, zero console errors) → `review: PASS`, then show the owner a live link.
