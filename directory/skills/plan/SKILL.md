---
name: plan
description: GJD Lite - build a 1-month / 3-month / open-ended interview prep plan for an analyzed job (or one plan for several jobs) from the fit gaps, split by the interview rounds of that company or market, with mock-interview checkpoints. Use when the user asks GJD for a prep or study plan for a job.
argument-hint: "<job-id> | --all [--lang <code>]"
---

> **First read `rules.md` in the `gjd-reference` skill** (this plugin's `skills/gjd-reference/` folder, next to this skill's folder). Follow its rules on data, safety and formulas. The packs, schemas and roles it names are in that folder.

# Plan

## Steps

1. **Inputs.** The profile, and the job's `jd.extracted.json` and `fit.json`. Without a job-id, list the analyzed jobs and ask. Without a fit %, run the analyze steps first. Use only the core JD fields (title, seniority, domain, role_family, years_required, must_have, nice_to_have, location, language): never the raw JD, so marketing text cannot shape the plan.
2. **Domain lock.** If the JD's domain and role family are clearly outside the profile's (a nursing role for a backend engineer), warn the user and do **not** build a plan.
3. **Market, packs and rounds** (rules.md). If the role or domain pack is `generic`, say so, and that a pack can be contributed.
4. **Plan id:** `<job-id>-p<N>`, N = 1 + the number of plans the job already has.
5. **Build** as the `plan-builder` role in `roles.md`, with the profile, `jd.extracted.json`, `fit.json`, the market pack, the role and domain packs, the rounds and the story bank (if any). Save it (schema `plan`) with `country` set to the market's country. Check every item against the schema before saving.
   If there is a story bank, list the STAR checkpoints that no story fits yet (a story fits when its competencies or skills match the checkpoint's item).
6. **Show the plan**, grouped by horizon (1 month / 3 months / open-ended): item id, skill, why (gap or soft skill), weight, hours per week, first two tasks. Mention items left out in `skipped`. Never show rubrics or sample answers: they would spoil the mock.
   Then the **interview process**: one line per round (id, name, interviewer, duration, items it tests) and its source. For a typical process, suggest asking the recruiter for the real one and rebuilding the plan when known.
7. **Next step:** a mock interview for mixed practice, or with `--round R1` to rehearse one round, or `--round loop` for the whole process. Without a story bank, suggest the stories command first. 2–3 sessions a week in the first month.

## `--all`: one plan for several jobs

1. List the analyzed jobs (or the ones named) with their missing and partial requirements. With fewer than 2 jobs, build a normal plan.
2. Apply the domain lock per job and say which jobs you left out.
3. Plan id `multi-<YYMMDD>-p<N>`, `job_id` `multi-<YYMMDD>`, `job_ids` set. Market: the primary one, unless all jobs share another.
4. Build as the `plan-builder` role in multi-job mode, with the packs of the most common role and domain and that market's rounds. Then apply **F8**: check every `req_refs`, set `frequency` and `weight`, order the items, and add items for any uncovered must-have.
5. Show the plan as above, plus a "needed by N of M jobs" column.
