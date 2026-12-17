---
name: stories
description: Build and keep the user's GJD story bank - real STAR+R stories (situation, task, action, result, reflection) for behavioral interview questions, drafted from the resume and completed with the user, checked so no fact is invented. Use for /gjd:stories, or when the user wants to prepare behavioral or "tell me about a time" answers.
argument-hint: "[build | list | add | edit <story-id> | coverage <plan-id>] [--lang <code>]"
---

# /gjd:stories

Arguments: `$ARGUMENTS`

Plugin folder: `${CLAUDE_PLUGIN_ROOT}`. Run GJD scripts with Python directly, e.g.
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/stories.py" …`, using the first of `python3`, `python`, `py -3`
whose `--version` prints Python 3.8 or later. On Windows, `python`/`python3` can be a Microsoft Store
stub that prints "Python was not found": skip it. If no Python works, stop and point the user to the
setup check in `/gjd:profile`.

The story bank is `.gjd/stories.json` (schema `stories`). Behavioral rounds ask for real past situations, so
every story must be true: facts come from the resume or from the user, never from you. A hook validates the
file on every write.

## Story format (STAR+R)
- `situation` and `task`: context and what was at stake, in two or three sentences.
- `action`: what the user did **personally** ("I", not "we"): decisions, trade-offs, how they convinced people.
- `result`: the outcome, with numbers the user actually has.
- `reflection`: what they learned or would do differently. Interviewers often ask for it.
- `competencies` (1–5): leadership, ownership, conflict, failure, influence, delivery, ambiguity, customer,
  teamwork, learning, innovation, prioritization, communication, pressure.
- `skills`: the technical or domain skills the story proves.
- `evidence_refs`: verbatim lines from `.gjd/resume.md` the story is built on.
- `confirmed_by_user`: true only after the user has read the story and confirmed every fact and number.
- `pitch`: a 30-second spoken version.

## `build` (default when the bank does not exist)
1. Read `.gjd/profile.json` and `.gjd/resume.md`. Reply in `language.reply` (or `--lang`); write stories in the
   resume's language.
2. Pick 6–8 resume achievements that together cover the most competencies. Always aim for one each of
   leadership or influence, conflict, failure, delivery under pressure and ownership: they are asked in almost
   every behavioral round. If the user has an analyzed job or plan, favour the competencies its soft items need.
3. Draft each story from the resume line only. Leave anything the resume does not say as a question, not a guess.
4. Go through the stories **one at a time**: show the draft, then ask the two or three questions that fill the
   gaps (what exactly was your part, what was hard, what was the measurable result, what would you do
   differently). Use the user's answers in their words. A failure story may have no resume line: then it comes
   from the user entirely (`source: "user"`, no `evidence_refs`).
5. When the user confirms a story, set `confirmed_by_user: true`, write it, and move to the next. The user may
   stop at any time; save what is done.
6. Run `stories.py check --stories ".gjd/stories.json" --resume ".gjd/resume.md"`. It rejects quotes that are not
   in the resume and, for unconfirmed stories, numbers the resume does not back. Fix what it reports by asking
   the user, never by changing facts yourself.
7. Show a coverage table: competency → story ids, and the competencies with no story yet (from the check output).

## `list`
Table: id, title, competencies, best mock score (`best_score`), times used, confirmed or not.

## `add` / `edit <story-id>`
Ask the user for the story (or the change), shape it into STAR+R, show it, write it after they confirm, then run
the check. New ids continue from the highest `ST<n>`.

## `coverage <plan-id>`
`stories.py match --stories ".gjd/stories.json" --plan ".gjd/plans/<plan-id>.json"` lists, for each STAR
checkpoint of the plan, the stories that fit. Report checkpoints without a story and offer to write one.

## Rules
- Never invent a situation, a number, a team size or a result. Ask.
- Keep names of people and employers' internal details out; roles and company names as in the resume are fine.
- Stories are the user's own data: do not show the plan's rubrics or sample answers while working on them.
- After building, suggest `/gjd:mock <plan-id> --focus soft` to practise telling them.
