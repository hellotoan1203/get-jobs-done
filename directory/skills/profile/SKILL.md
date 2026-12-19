---
name: profile
description: GJD Lite - create or update the job seeker's profile from their resume (skills, years, domains, achievements, target countries, salary expectations, languages), or change the countries they apply to. Use when the user shares a CV for GJD, types the profile command, or wants to change where they apply.
argument-hint: "<resume file or pasted text> | markets [add <country> | remove <country> | primary <country>] [--lang <code>]"
---

> **First read `rules.md` in the `gjd-reference` skill** (this plugin's `skills/gjd-reference/` folder, next to this skill's folder). Follow its rules on data, safety and formulas. The packs, schemas and roles it names are in that folder.

# Profile

Build the profile, the base for every other GJD command.

## Countries the user applies to (markets)

Each entry of `markets`: `{"code": <pack>, "country": <ISO 3166-1 alpha-2>, "location": <city, country>, "remote": <bool>, "primary": <bool>}`.
- `country`: two upper-case letters (AE, VN, SG, DE…).
- `location`: as job boards write it ("Dubai, United Arab Emirates"); the country name alone if any city is fine.
- `code`: the pack in `markets/` whose `countries:` list contains the country; `generic` if none does. Say once that results for a generic country have low salary confidence, and that a pack can be contributed.
- `remote: true` adds remote jobs open to that country. Exactly one entry is `primary`.
- The market comes from where the user **wants** to work, never from their work history.

**If the request is about markets only**, do not re-read the resume:
- show the list and ask what to change; or
- `add <country or city>`: work out the country and location (ask if ambiguous, like "Georgia"), pick the pack, ask about remote jobs, and ask for that country's salary minimum and target in the pack's default currency, period and basis (stored in the entry's own `salary`; the user may skip it);
- `remove <country>` (ask which becomes primary if needed) or `primary <country>`.
Save with `updated_at` = today and show the list.

## Steps

1. **Get the resume.** A file the user attached or named (PDF, Word, Markdown, text), or pasted text. If you cannot read the file type, ask for a PDF or the pasted text. If a profile already exists, ask whether to update it or start again.
2. **Parse it** as the `resume-parser` role in `roles.md`: career facts, verbatim evidence, and `resume_text` with every contact detail removed.
3. **Languages.** `language.resume` = the resume's language. `language.reply` = `--lang`, else the language the user writes in, else the resume's. From here on, reply in it.
4. **Ask what the resume cannot tell you**, in one short message:
   - which countries they apply to (cities, and whether remote jobs count); propose the `markets` entries and mark one primary;
   - salary walk-away minimum and target, in the primary market's default currency, period and basis from its pack (either may stay empty);
   - confirm the domains you found (banking, insurance…), since they decide the domain questions later.
5. **Confirm before saving**: headline, level, years, top skills with levels, domains, markets, salary, languages. Save only after the user confirms or corrects it.
6. **Save** the resume text (`.gjd/resume.md`) and the profile (`.gjd/profile.json`, schema `profile`): `version: 1`, `headline`, `years_experience`, `level`, `roles`, `domains`, `skills`, `achievements`, `markets`, `salary {currency, period, basis, min, target}`, `language {resume, reply}`, `resume_file: ".gjd/resume.md"`, `updated_at`. Never store contact details.
7. **Next step:** paste a job description for the analyze command, and build the story bank with the stories command.
