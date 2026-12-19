---
name: debrief
description: GJD Lite - debrief a real interview round for a GJD job - map the questions asked to plan items, score them with the user, update the plan and the salary anchor, and keep the questions for future mocks. Use when the user wants to go over a real interview they just had.
argument-hint: "<job-id> [--lang <code>]"
---

> **First read `rules.md` in the `gjd-reference` skill** (this plugin's `skills/gjd-reference/` folder, next to this skill's folder). Follow its rules on data, safety and formulas. The packs, schemas and roles it names are in that folder.

# Debrief

## Steps

1. **Load** the profile, the job's `jd.extracted.json` and its latest plan. Without a plan, build one first.
2. **Hear the story.** Ask for the round (match it to a round in `plan.rounds` if one fits; note real steps that differ from the plan for the next rebuild), the date, the interviewer's role (a role only, never a name), and each question with how they answered. Ask follow-ups only where an answer is too vague to score.
3. **Map and score together.** For each question: the closest plan item (or none; suggest a new item when several questions point at an uncovered skill), and a proposed score 0–4 against that item's rubric (**F11**) with a one-line reason, quoting the user's words. Show all proposals in one table. **The user decides the final score.**
4. **Save the session**: `session-id` = `r<YYMMDD>-<HHMM>`, `kind: "real"`, `status: "graded"`, `round`, `round_id`, `language`, `persona` = the interviewer's role, and each question with `q_id` (`R1`, `R2`…), `item_id`, `question`, `answer`, `score`, `quote`, `rationale`, `borderline: false`, and `story_id` when the user told a bank story. Offer to add a good new story to the bank.
5. **Save the questions** in the job's `questions.json` (schema `questions`): a round with `date`, `round`, `interviewer`, `session_id` and the questions with `item_id` and `score`. Later mocks ask in the same style.
6. **Update** the story bank (uses and best scores), plan progress (**F7**) and the anchor (**F4–F6**; a real interview counts 1.5×).
7. **Report:** what went well, the items to work on before the next round, the new anchor next to the previous one, and the market pack's negotiation tips. If the employer already named a number, do not counter at once: reset their anchor with market data first, then give yours.
