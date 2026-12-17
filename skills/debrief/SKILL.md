---
name: debrief
description: Debrief a real interview round for a GJD job - map the questions asked to plan items, score them with the user, update the plan and the salary anchor, and save the questions for future mocks. Use for /gjd:debrief, or when the user wants to go over a real interview they just had.
argument-hint: "<job-id> [--lang <code>]"
disable-model-invocation: true
---

# /gjd:debrief

Arguments: `$ARGUMENTS`

Plugin folder: `${CLAUDE_PLUGIN_ROOT}`. Run GJD scripts with Python directly, e.g.
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/score.py" …`, using the first of `python3`, `python`, `py -3`
whose `--version` prints Python 3.8 or later. On Windows, `python`/`python3` can be a Microsoft Store
stub that prints "Python was not found": skip it. If no Python works, stop and point the user to the
setup check in `/gjd:profile`. Never compute scores or anchors yourself instead.

Real interviews count more than mocks: `score.py` weighs a real session 1.5×.

## Steps

1. **Load** `.gjd/profile.json`, `.gjd/jobs/<job-id>/jd.extracted.json` and the job's latest plan (`.gjd/plans/<job-id>-p<N>.json`, highest N). If there is no plan, run `/gjd:plan <job-id>` first. Reply in `language.reply` (or `--lang`).

2. **Hear the story.** Ask the user for: the round (e.g. "technical round 2"; match it to a round in `plan.rounds` if one fits, and if the real process differs from the plan's rounds, note the real steps for the next `/gjd:plan`), the date, the interviewer's role (a role only, never a name), and each question they were asked with how they answered. Free text is fine; ask follow-ups only where an answer is too vague to score.

3. **Map and score together.** For each question:
   - Map it to the closest plan item (`item_id`), or `null` if nothing fits. Suggest a new plan item when several questions point at a skill the plan does not cover.
   - Propose a score 0–4 against that item's rubric (4 excellent · 3 solid · 2 partial · 1 weak · 0 wrong or no answer) with a one-line reason, and use the user's own words as the quote.
   - **The user decides the final score.** Show your proposals in one table and let them adjust.

4. **Write the session** `.gjd/sessions/<plan-id>/<session-id>.json` with `session-id` = `r<YYMMDD>-<HHMM>`, `kind: "real"`, `status: "graded"`, `round`, `round_id` (the matching plan round, or null), `language`, `persona` = the interviewer's role, and each question with `q_id` (`R1`, `R2`…), `item_id`, `question`, `answer` (the user's account), `score`, `quote`, `rationale`, `borderline: false`.

   For behavioral questions, set `story_id` when the user told a story from `.gjd/stories.json`. If they told a good story that is not in the bank, offer to add it with `/gjd:stories add` (source `debrief`).

5. **Save the questions** in `.gjd/jobs/<job-id>/questions.json` (schema `questions`): append a round with `date`, `round`, `interviewer`, `session_id` and the questions with `item_id` and `score`. Later mocks for this job ask questions in the same style.

6. **Update** plan progress, the story bank and the anchor:
   - if `.gjd/stories.json` exists: `stories.py record --stories ".gjd/stories.json" --session "<session file>" --write`
   - `score.py progress --plan "<plan file>" --sessions ".gjd/sessions/<plan-id>" --write`
   - `score.py anchor --profile ".gjd/profile.json" --plan "<plan file>" --sessions ".gjd/sessions/<plan-id>" --salary ".gjd/jobs/<job-id>/salary.json" --write "<session file>"` (leave out `--salary` if that file does not exist)

7. **Report:** what went well, the items to work on before the next round, the new anchor next to the previous one, and a reminder of the negotiation tips in the market pack. If the employer has already named a number, do not counter it straight away: first use market data to reset their anchor, then give yours.
