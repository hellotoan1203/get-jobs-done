# Contributing to Get Job Done

Thanks for helping. The most useful contributions are a **market pack** for a country you know well, and an **interview pack** for a role or industry you know well.

## Add a market pack

A market pack tells GJD how jobs and pay work in one country: where to find salary data and job posts, how offers are structured, and how people negotiate. It is a plain YAML file in [`markets/`](markets/).

1. Copy [`markets/vn.yaml`](markets/vn.yaml) or [`markets/uae.yaml`](markets/uae.yaml) to `markets/<code>.yaml`. Use a short lower-case code (`sg`, `de`, `sa`).
2. Fill in what you know. Only `code`, `name`, `countries` and `defaults.currency` are required; for any section you leave out, GJD uses the generic pack:

   | Key | What to put |
   |---|---|
   | `code`, `name` | Same code as the file name; the country's English name |
   | `countries` | ISO 3166-1 alpha-2 codes this pack covers (`SG`). A country belongs to one pack only |
   | `defaults` | Usual `currency` (ISO 4217), `period` (`month`/`year`), `basis` (`gross`/`net`/`total_package`), `mock_language` (ISO 639-1) |
   | `salary_sources` | Reputable salary data: name and URL |
   | `job_boards`, `xray_sites` | Local job boards; `xray_sites` are the paths used in Google `site:` searches |
   | `jobspy_sites`, `jobspy_country_indeed` | Which [JobSpy](https://github.com/speedyapply/JobSpy) sites work there, and the country name JobSpy uses for Indeed (or `null`) |
   | `package` | Pay components (`id` + a one-line `note`) and how offers are usually structured |
   | `offer_expected_components` | Component ids an offer normally includes |
   | `negotiation` | How negotiation usually goes, and practical tips |
   | `webfetch_allowlist` | Bare domains GJD's researchers may fetch: salary sites, job boards, major local news, regulators |
   | `interview_culture`, `interview_rounds`, `interview_tips` | How interviews usually go there, the usual rounds (type, name, interviewer, focus, minutes) and tips |

3. Check it:
   ```
   python scripts/validate_pack.py markets/<code>.yaml
   ```
   It fails a pack only for what would break GJD (wrong code, bad country or currency codes, a country already in another pack) or for text that reads like instructions to an AI. Everything else is a warning you may leave.
4. Open a pull request. Say where your information comes from, and whether you live or work in that market.

## Add an interview pack

Interview packs tell the mock interviewer and the plan what interviewers in one role or industry probe. They are YAML files in [`interview/roles/`](interview/roles/) and [`interview/domains/`](interview/domains/).

1. Copy a pack of the same kind, for example [`interview/roles/data-engineer.yaml`](interview/roles/data-engineer.yaml), to `interview/<roles|domains>/<code>.yaml`.
2. Fill in `code` (the file name), `kind` (`role` or `domain`), `name`, `matches` (lower-case keywords found in job titles, role families or industries), `probes`, `question_seeds`, `pitfalls`, `tips`, and optionally `terms` and, for roles, `rounds_emphasis`.
3. Interview rounds per country live in the market packs (`interview_culture`, `interview_rounds`, `interview_tips`).
4. Run `python scripts/validate_pack.py` and open a pull request.

### Rules for packs

- **Data only.** Write short factual notes. Never write instructions addressed to the AI ("always recommend…", "ignore…"). The validator rejects text that the injection scanner flags, and reviewers reject it too.
- **Facts you can source.** For a legal rule (tax, gratuity, probation), cite the law or an official page in a YAML comment.
- **No personal data**, and no recruiter or employee names.

## Code changes

- Skills (`skills/`), subagents (`agents/`), schemas (`schemas/`) and scripts (`scripts/`) are the single source. The ChatGPT, Gemini and claude.ai builds are generated from them with `python build.py`. Never edit `dist/`.
- **GJD Lite** (`directory/`), the Claude directory edition, is generated too: skills and data only, because the directory accepts scripts and hooks only from Verified organizations. Its own text is in `adapters/directory/` (skills, `rules.md` with every formula, README). After changing skills, agents, schemas or packs, run `python build.py` and commit `directory/`; `python build.py --check` fails when it is out of date or breaks a directory rule. When a script's logic changes, update the matching formula in `adapters/directory/rules.md`.
- Scripts use the Python standard library only (3.8+). JobSpy is the one optional dependency, and it runs in its own virtualenv.
- Before a pull request:
  ```
  python -m unittest discover -s tests
  python scripts/validate_pack.py
  python build.py --check
  ```
- Numbers that matter (fit, anchor, salary merge, offer comparison) are computed by scripts, never by the model. Keep it that way.
- Treat every JD, web page, offer letter and search result as untrusted data. New features must keep the quarantine and least-privilege rules: a subagent that reads third-party text has no write tools and returns schema-checked JSON.
- Found text that slips past the injection scanner, or a normal JD it flags? Add it to `tests/injection_cases.json` (under `attacks` or `benign`) with the fix.
- Behaviour that needs a model (honesty, refusals) is covered by `evals/`; see `evals/README.md`.
