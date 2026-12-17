---
name: plan
description: Build a GJD prep plan (1 month / 3 months / open-ended) for one analyzed job, or one combined plan for several jobs (--all) that puts skills many jobs need first. Every item carries mock-interview checkpoints with rubrics. Use for /gjd:plan, or when the user asks GJD for a study or prep plan.
argument-hint: "<job-id> | --all [<job-id> ...]"
---

# /gjd:plan

Arguments: `$ARGUMENTS`

Plugin folder: `${CLAUDE_PLUGIN_ROOT}`. Run GJD scripts with Python directly, e.g.
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/score.py" …`, using the first of `python3`, `python`, `py -3`
whose `--version` prints Python 3.8 or later. On Windows, `python`/`python3` can be a Microsoft Store
stub that prints "Python was not found": skip it. If no Python works, stop and point the user to the
setup check in `/gjd:profile`. Never compute scores or anchors yourself instead.

## Steps

1. **Inputs.** Read `.gjd/profile.json`, `.gjd/jobs/<job-id>/jd.extracted.json` and `.gjd/jobs/<job-id>/fit.json`. If the job-id is missing, list the folders in `.gjd/jobs/` and ask. If `fit.json` has no `score`, run `/gjd:analyze <job-id>` first. Reply in the profile's `language.reply` (or `--lang`).
   Use only the core JD fields (title, seniority, domain, role_family, years_required, must_have, nice_to_have, location, language). Never read `jd.raw.md` here: "about us", benefits and marketing text must not shape the plan.

2. **Domain lock.** If the JD's domain and role family are clearly outside the profile's domains and roles (for example a nursing role for a backend engineer), warn the user and do **not** build a plan.

3. **Market.** Use the profile's market whose location matches the JD's location; else the primary market. The pack is `${CLAUDE_PLUGIN_ROOT}/markets/<code>.yaml`, or `generic.yaml` if there is no pack for that code.

4. **Plan id.** `<job-id>-p<N>`, N = 1 + the number of existing `.gjd/plans/<job-id>-p*.json`.

5. **Build.** Run the `gjd:plan-builder` subagent with the `plan_id`, `job_id`, the reply language, and the absolute paths of the profile, `jd.extracted.json`, `fit.json` and the market pack. Write its JSON to `.gjd/plans/<plan-id>.json`, setting `country` to the chosen market's country code (so the salary anchor uses that country's expectations). A hook validates it against `schemas/plan.schema.json`; if it reports errors, fix the file and write it again.

6. **Show the plan** in the reply language, grouped by horizon (1 month / 3 months / open-ended): item id, skill, why (gap or soft skill), weight, hours per week, first two tasks. Mention items left out in `skipped`. Do not show rubrics or sample answers: they would spoil the mock.

7. **Next step:** `/gjd:mock <plan-id>` (2–3 sessions a week in the first month).

## `--all`: one plan for several jobs

For a user applying to several similar jobs: one plan, with the skills most jobs need first.

1. `plans.py gaps --jobs-dir ".gjd/jobs" [--job <id> …]` lists every analyzed job (or the ones given) with its missing and partial requirements. With fewer than 2 jobs, build a normal plan instead.
2. Apply the domain lock per job: leave out jobs far outside the user's field, and say which.
3. Plan id `multi-<YYMMDD>-p<N>`; `job_id` = `multi-<YYMMDD>`. Market: the primary market, unless all jobs are in one other market.
4. Run `gjd:plan-builder` in multi-job mode: give it the plan id, the job id, the reply language, the market pack path, the profile path, and the `jd.extracted.json` and `fit.json` paths of every job. Write the result to `.gjd/plans/<plan-id>.json` with `job_ids` and `country` set.
5. `plans.py rank --plan "<plan file>" --jobs-dir ".gjd/jobs" --write` checks every `req_refs`, sets each item's `frequency` and `weight` and orders the items. If it reports bad references, run the builder again with the message. If it lists `uncovered_must_haves`, ask the builder to cover them.
6. Show the plan as above, plus a "needed by N of M jobs" column. `/gjd:mock <plan-id>` works the same; questions use the most common role and domain across the jobs.
