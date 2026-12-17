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

4. **Interview packs and rounds.**
   - `interview.py pick --role-family "<role_family>" --title "<title>" --domain "<domain>" [--industry "<company.json facts.industry.value>"]` gives the role and domain packs. When nothing matches, it returns the `generic` pack (`fallback: true`); say so, and mention that a pack for this role or industry can be contributed.
   - `interview.py rounds --market <code> --role <role pack code> --jd ".gjd/jobs/<job-id>/jd.extracted.json" [--company ".gjd/jobs/<job-id>/company.json"] [--questions ".gjd/jobs/<job-id>/questions.json"]` gives the rounds to prepare for: the process the JD states, else the one candidates reported for the company, else the market's typical process.

5. **Plan id.** `<job-id>-p<N>`, N = 1 + the number of existing `.gjd/plans/<job-id>-p*.json`.

6. **Build.** Run the `gjd:plan-builder` subagent with the `plan_id`, `job_id`, the reply language, the rounds JSON, and the absolute paths of the profile, `jd.extracted.json`, `fit.json`, the market pack, the role and domain packs (if picked) and `.gjd/stories.json` (if it exists). Write its JSON to `.gjd/plans/<plan-id>.json`, setting `country` to the chosen market's country code (so the salary anchor uses that country's expectations). A hook validates it against `schemas/plan.schema.json`; if it reports errors, fix the file and write it again.
   If `.gjd/stories.json` exists, run `stories.py match --stories ".gjd/stories.json" --plan "<plan file>"` and mention STAR checkpoints that have no story yet.

7. **Show the plan** in the reply language, grouped by horizon (1 month / 3 months / open-ended): item id, skill, why (gap or soft skill), weight, hours per week, first two tasks. Mention items left out in `skipped`. Do not show rubrics or sample answers: they would spoil the mock.
   Then the **interview process**: one line per round (id, name, interviewer, duration, items it tests), and where it comes from (stated in the JD / reported by candidates / typical for the market). For a typical process, suggest asking the recruiter for the real one and re-running `/gjd:plan` when known.

8. **Next step:** `/gjd:mock <plan-id>` for mixed practice, `/gjd:mock <plan-id> --round R1` to rehearse one round, or `--round loop` for the whole process. If there is no story bank yet, suggest `/gjd:stories` first. 2–3 sessions a week in the first month.

## `--all`: one plan for several jobs

For a user applying to several similar jobs: one plan, with the skills most jobs need first.

1. `plans.py gaps --jobs-dir ".gjd/jobs" [--job <id> …]` lists every analyzed job (or the ones given) with its missing and partial requirements. With fewer than 2 jobs, build a normal plan instead.
2. Apply the domain lock per job: leave out jobs far outside the user's field, and say which.
3. Plan id `multi-<YYMMDD>-p<N>`; `job_id` = `multi-<YYMMDD>`. Market: the primary market, unless all jobs are in one other market.
4. Run `gjd:plan-builder` in multi-job mode: give it the plan id, the job id, the reply language, the market pack path, the profile path, the `jd.extracted.json` and `fit.json` paths of every job, the packs picked from the most common role and domain, the market's rounds (`interview.py rounds --market <code> --role <role pack code>`), and `.gjd/stories.json` if it exists. Write the result to `.gjd/plans/<plan-id>.json` with `job_ids` and `country` set.
5. `plans.py rank --plan "<plan file>" --jobs-dir ".gjd/jobs" --write` checks every `req_refs`, sets each item's `frequency` and `weight` and orders the items. If it reports bad references, run the builder again with the message. If it lists `uncovered_must_haves`, ask the builder to cover them.
6. Show the plan as above, plus a "needed by N of M jobs" column. `/gjd:mock <plan-id>` works the same; questions use the most common role and domain across the jobs.
