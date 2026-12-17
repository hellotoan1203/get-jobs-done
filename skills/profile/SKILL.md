---
name: profile
description: Create or update the Get Job Done (GJD) profile from the user's resume - skills, years, domains, achievements, target countries, salary expectations and languages - or add, remove and reorder the countries the user applies to. Use for /gjd:profile, or when the user asks GJD to read their CV or to change where they want to work.
argument-hint: "<path to resume .pdf|.docx|.md|.txt> | markets [add <country or city> | remove <country> | primary <country>] [--lang <code>]"
---

# /gjd:profile

Build `.gjd/profile.json`, the base for every other GJD command.

Arguments: `$ARGUMENTS`

## Countries the user applies to (markets)

Each entry of `markets` is one country the user applies to:
`{"code": <pack>, "country": <ISO 3166-1 alpha-2>, "location": <city, country>, "remote": <bool>, "primary": <bool>}`.
- `country`: two upper-case letters (AE, VN, SG, DE…). This is what scans and salary research target.
- `location`: how job boards write it ("Dubai, United Arab Emirates", "Ho Chi Minh City, Vietnam"); the country name alone if any city is fine.
- `code`: the pack in `${CLAUDE_PLUGIN_ROOT}/markets/` whose `countries:` list contains the country; `generic` if none does. Results for a generic country work, but salary confidence is low and negotiation tips are generic. Say so once, and mention that a pack can be contributed.
- `remote: true` adds remote jobs open to that country.
- Exactly one entry is `primary`: the default for `/gjd:scan` and for jobs with no clear location.
- The market comes from where the user **wants** to work, never from their work history.

**If the arguments start with `markets`**, manage countries only. Do not re-read the resume.
- `markets` alone: show the current list and ask what to change.
- `markets add <country or city>`: work out the country code and a location; ask the user to confirm if the name is ambiguous ("Georgia"); pick the pack; ask whether to include remote jobs. Ask for the salary min/target **for that country** in its pack's default currency, period and basis (generic: the country's usual currency, monthly, gross) and store them in the entry's own `salary`. They override the profile-level `salary` for jobs in that country. The user may skip it; then the profile-level numbers are used, converted by the salary research where needed.
- `markets remove <country>`: remove it. If it was primary, ask which one becomes primary.
- `markets primary <country>`: move the flag.
- Write `profile.json` with `updated_at` = today, then show the list.

Plugin folder: `${CLAUDE_PLUGIN_ROOT}`. Run GJD scripts with Python directly, e.g.
`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/score.py" …`, using the first of `python3`, `python`, `py -3`
whose `--version` prints Python 3.8 or later. On Windows, `python`/`python3` can be a Microsoft Store
stub that prints "Python was not found": skip it. If no Python works, stop and point the user to the
setup check in `/gjd:profile`. Never compute scores or anchors yourself instead.

## Steps

0. **Setup check** (run it the first time, when `.gjd/profile.json` does not exist yet, or when the user asks for it). Use whatever shell tool you have.
   - **Python 3.8+**: try `python3 --version`, `python --version`, `py -3 --version`. A Windows Store stub prints "Python was not found" and does not count.
   - **Hooks need bash.** If your shell tool is Bash, hooks can run. If you only have PowerShell (Windows), Claude Code did not find Git Bash. Look for `bash.exe` in `C:\Program Files\Git\bin\`, in `%USERPROFILE%\scoop\apps\git\current\bin\`, or in the `bin` folder next to `(Get-Command git).Source`.
   - Report the result in one short message, in the user's language:
     | Missing | What stops working | Fix (Windows) | Fix (macOS / Linux) |
     |---|---|---|---|
     | Python | fit %, grading, plan progress and salary anchor, so GJD cannot continue | `winget install --id Python.Python.3.12 -e`, then open a new terminal | `brew install python` / the distro's `python3` package |
     | Git Bash | hooks only: schema checks, injection scan on save, subagent read limits, session summary | `winget install --id Git.Git -e`, then restart Claude Code | nothing: bash is built in |
     | Git installed but `bash.exe` not detected | hooks only | ``[Environment]::SetEnvironmentVariable("CLAUDE_CODE_GIT_BASH_PATH", "<path to bash.exe>", "User")``, then restart the editor | — |
   - Offer to run the install command, and run it **only if the user agrees**. Never install anything silently.
   - Without Python, stop here. Without bash, continue: tell the user that GJD works, but without the hook checks.

1. **Find the resume.** Take the path from the arguments. If there is none, ask for it. Accept PDF, Word `.docx`, Markdown or text. If `.gjd/profile.json` already exists, say so and ask whether to update it or start again.
   - **`.docx`:** convert it first with `doc_text.py "<path>" --out ".gjd/tmp/resume-source.md"` and give the parser that file instead. Delete `.gjd/tmp/resume-source.md` after step 7: it still holds contact details. If the script says the file is an old `.doc`, has no text (only images) or is not a Word file, ask the user to save it as `.docx` or PDF.
   - Other formats (`.doc`, `.odt`, `.pages`, images): ask the user to save it as `.docx` or PDF.

2. **Prepare the data folder.** Data lives in `.gjd/` in the current project. If the project is a git repository and `.gitignore` does not already ignore `.gjd/`, add a line `.gjd/` to it and tell the user.

3. **Parse.** Run the `gjd:resume-parser` subagent with the absolute resume path. It returns JSON with career facts and `resume_text`, without contact details.

4. **Languages.**
   - `language.resume` = the parser's `language_resume`.
   - `language.reply` = `--lang` if given; otherwise the language the user writes to you in; if that is unclear, the resume's language.
   - From here on, talk to the user in `language.reply`.

5. **Ask what the resume cannot tell you**, in one short message:
   - **Which countries they apply to** (one or several, a city if they have one in mind, and whether remote jobs count). Build the `markets` entries as described under "Countries the user applies to", propose them, and mark one `primary`. Tell them they can change this later with `/gjd:profile markets add <country>`.
   - **Salary expectations** in the primary market's default currency, period and basis (read them from the pack): walk-away minimum and target. Either may be left empty.
   - Confirm the domains you found (banking, insurance…), since they decide the domain questions in plans and mocks.

6. **Confirm before writing.** Show a short summary: headline, level, years, top skills with levels, domains, markets, salary min/target, languages. Write only after the user confirms or corrects it.

7. **Write the files.**
   - `.gjd/resume.md` ← the parser's `resume_text` (later steps quote evidence from it).
   - `.gjd/profile.json` ← matching `${CLAUDE_PLUGIN_ROOT}/schemas/profile.schema.json`: `version: 1`, `headline`, `years_experience`, `level`, `roles`, `domains`, `skills`, `achievements`, `markets`, `salary {currency, period, basis, min, target}`, `language {resume, reply}`, `resume_file: ".gjd/resume.md"`, `updated_at` (today, `YYYY-MM-DD`).
   - **Never store** name, phone, email, address, date of birth or any ID number. The schema refuses extra fields and a hook rejects contact details. If the hook reports a schema error, fix the file and write it again.

8. **Next step.** Tell the user they can paste a job description with `/gjd:analyze`, and build their story bank for behavioral questions with `/gjd:stories`.
