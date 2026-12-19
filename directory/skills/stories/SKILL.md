---
name: stories
description: GJD Lite - build and keep the user's story bank of real STAR+R stories (situation, task, action, result, reflection) for behavioral interview questions, drafted from the resume and completed with the user, with no invented facts. Use when the user wants to prepare behavioral or "tell me about a time" answers.
argument-hint: "[build | list | add | edit <story-id> | coverage <plan-id>] [--lang <code>]"
---

> **First read `rules.md` in the `gjd-reference` skill** (this plugin's `skills/gjd-reference/` folder, next to this skill's folder). Follow its rules on data, safety and formulas. The packs, schemas and roles it names are in that folder.

# Story bank

## Story format (STAR+R, schema `stories`)
- `situation` and `task`: context and what was at stake, in two or three sentences.
- `action`: what the user did **personally** ("I", not "we"): decisions, trade-offs, how they convinced people.
- `result`: the outcome, with numbers the user actually has.
- `reflection`: what they learned or would do differently.
- `competencies` (1–5): leadership, ownership, conflict, failure, influence, delivery, ambiguity, customer, teamwork, learning, innovation, prioritization, communication, pressure.
- `skills`: the technical or domain skills the story proves.
- `evidence_refs`: verbatim resume lines the story is built on.
- `confirmed_by_user`: true only after the user has confirmed every fact and number.
- `pitch`: a 30-second spoken version.

## `build` (default when there is no bank)
1. Read the profile and the resume text. Reply in `language.reply`; write stories in the resume's language.
2. Pick 6–8 achievements that together cover the most competencies. Aim for one each of leadership or influence, conflict, failure, delivery under pressure and ownership. If there is a plan, favour the competencies its soft items need.
3. Draft each story from the resume line only. Anything the resume does not say becomes a question, never a guess.
4. Go through the stories **one at a time**: show the draft, ask the two or three questions that fill the gaps (your part, what was hard, the measurable result, what you would do differently), and use the answers in the user's words. A failure story may come from the user entirely (`source: "user"`, no `evidence_refs`).
5. When the user confirms a story, set `confirmed_by_user: true`, save it, and move on. The user may stop at any time.
6. Run the honesty check **F10** on the bank. Fix what it finds by asking the user, never by changing facts yourself.
7. Show coverage: competency → story ids, and the competencies with no story yet.

## `list`
Table: id, title, competencies, best mock score, times used, confirmed or not.

## `add` / `edit <story-id>`
Ask for the story or the change, shape it into STAR+R, show it, save it after the user confirms, then run **F10**. New ids continue from the highest `ST<n>`.

## `coverage <plan-id>`
For each STAR checkpoint of the plan, the stories whose competencies or skills fit its item best. Report checkpoints without a story and offer to write one.

## Rules
- Never invent a situation, a number, a team size or a result. Ask.
- Leave out names of people and employers' internal details; roles and company names as in the resume are fine.
- Do not show the plan's rubrics or sample answers while working on stories.
- Afterwards, suggest a mock with `--focus soft` to practise telling them.
