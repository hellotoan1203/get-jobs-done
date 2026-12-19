---
name: tailor
description: GJD Lite - write a CV tailored to one analyzed job using only evidence already in the user's resume, check every claim, show the changes for approval and save it. Use when the user asks GJD to adapt their CV to a job.
argument-hint: "<job-id>"
---

> **First read `rules.md` in the `gjd-reference` skill** (this plugin's `skills/gjd-reference/` folder, next to this skill's folder). Follow its rules on data, safety and formulas. The packs, schemas and roles it names are in that folder.

# Tailor the CV

## Steps

1. **Inputs:** the resume text, the profile, and the job's `fit.json` and `jd.extracted.json`. Otherwise run the profile or analyze steps first.
2. **Tailor** as the `cv-tailor` role in `roles.md`. Save `cv.json` (schema `cv`).
3. **Honesty check** with **F10**. If a quote is not in the resume, a number is not backed, or a skill is not listed, redo those lines from the evidence. Never keep a claim the resume does not back. After two tries, show the user what is still flagged.
4. **Render** the CV as Markdown (`cv.md`): a first line `[Your name] · [email] · [phone] · [city]`, then the sections in the order of `cv.json`. Show the user:
   - the reordered sections, and every reworded bullet next to its original resume quote;
   - the bullets marked for emphasis: "the mock will ask you about these";
   - `gaps_not_in_cv`: requirements left out for lack of evidence, and the plan items that cover them.
   Ask the user to approve, change or discard. On discard, delete `cv.json` and `cv.md`.
5. **Contact details:** GJD never stores them; the user fills in the first line when sending the CV. If they want a Word or PDF file and you can create files, offer it.
6. **Next step:** mocks for this job now also ask the user to defend the emphasized bullets.
