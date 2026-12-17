---
name: tailor
description: Write a CV tailored to one analyzed job using only evidence already in the user's resume, check every claim, show the diff for approval and save it. Use for /gjd:tailor, or when the user asks GJD to adapt their CV to a job.
argument-hint: "<job-id> [--export docx|pdf]"
disable-model-invocation: true
---

# /gjd:tailor

Arguments: `$ARGUMENTS`

Plugin folder: `${CLAUDE_PLUGIN_ROOT}`. Run GJD scripts with Python directly, e.g.
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/tailor.py" …`, using the first of `python3`, `python`, `py -3`
whose `--version` prints Python 3.8 or later (skip a Windows Store stub).

The CV is a **draft for the user**. GJD never sends it anywhere: the user reviews it and sends it themselves.

## Steps

1. **Inputs.** `.gjd/resume.md`, `.gjd/profile.json`, `.gjd/jobs/<job-id>/fit.json` and `jd.extracted.json` must exist. Otherwise run `/gjd:profile` or `/gjd:analyze` first. Reply in `language.reply`.

2. **Tailor.** Run the `gjd:cv-tailor` subagent with the absolute paths of those four files. Write its JSON to `.gjd/jobs/<job-id>/cv.json`; a hook checks the schema.

3. **Honesty check.**
   `tailor.py check --cv "<…>/cv.json" --resume ".gjd/resume.md"`
   If it reports unbacked claims (a quote not in the resume, a number the resume does not contain, a skill it does not list), run the subagent again with the script's message. Never fix the problems by editing claims yourself. Repeat at most twice, then show the user what is still flagged.

4. **Render and diff.**
   `tailor.py render --cv "<…>/cv.json" --resume ".gjd/resume.md" --out "<…>/cv.md"`, then
   `tailor.py diff --resume ".gjd/resume.md" --cv "<…>/cv.md"`.
   Show the user, in the reply language:
   - the diff (or, if long, the reordered sections and every reworded bullet next to its original quote);
   - the bullets marked for emphasis: "the mock will ask you about these";
   - `gaps_not_in_cv`: requirements left out because the resume has no evidence, and the plan items that cover them.
   Ask the user to approve, ask for changes, or discard. On discard, delete `cv.json` and `cv.md`.

5. **Contact details.** `cv.md` starts with a placeholder line. GJD never stores contact details, so the user fills it in when they export or send the CV.

6. **Export (optional).** With `--export docx|pdf`, or if the user asks: `tailor.py export --cv "<…>/cv.md" --format docx`. It needs pandoc. If pandoc is missing, say so and leave the Markdown file.

7. **Next step.** `/gjd:mock <plan-id>` now also asks the user to defend the emphasized bullets.
