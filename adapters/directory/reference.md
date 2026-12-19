---
name: gjd-reference
description: GJD Lite reference - the shared rules, formulas, market packs (countries, salary sources, interview rounds and tips), interview packs per role and industry, data schemas and role instructions that every GJD Lite skill reads first. Use it together with the other GJD Lite skills (profile, scan, analyze, plan, stories, mock, debrief, tailor, offer), not on its own.
---

# GJD Lite reference

This folder holds what every GJD Lite skill needs:

- `rules.md`: where data lives, the safety rules, how to pick packs and interview rounds, and every formula. **Read it first.**
- `roles.md`: the step-by-step roles (resume parser, JD extractor, fit assessor, company and salary researchers, plan builder, mock grader, CV tailor, offer extractor) with their rules and output formats.
- `schemas.json`: the data formats, one schema per file type.
- `markets/<code>.yaml`: one pack per market: countries, currency and salary basis, job sites, salary sources, package components, negotiation tips, interview culture, typical interview rounds and tips. `generic.yaml` covers any other country.
- `interview/roles/<code>.yaml` and `interview/domains/<code>.yaml`: what interviewers probe for a role or an industry, typical questions, pitfalls and tips. `generic.yaml` in each is the fallback.

When the user just asks what GJD can do, list the commands: profile, scan, analyze, plan, stories, mock, debrief, tailor, offer.
