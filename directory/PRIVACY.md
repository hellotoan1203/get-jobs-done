# Privacy policy

Last updated: 2026-12-19

This policy covers Get Job Done (GJD): the Claude Code plugin `gjd` and the Claude directory edition `gjd-lite`. GJD is open source, and its authors run no server or service for it.

## What GJD reads

- **Your resume**, when you share it. GJD removes contact and identity details (name, email, phone, street address, date of birth, ID and passport numbers, photos, personal social links) before keeping anything.
- **Job descriptions, offer letters and interview notes** that you share.
- **Public web pages and search results**, when you ask for a job scan, company research or salary data.

## What GJD stores, and where

- Career facts from your resume (skills, years, roles, achievements), your target countries and salary expectations, analyzed jobs, prep plans, mock interview sessions, stories and offers.
- They stay **with you**: in a `.gjd/` folder in your own project when Claude can write files there, or in a `gjd-state.json` file that you download and keep yourself.
- GJD never stores contact details. You can delete the `.gjd/` folder or the state file at any time; nothing is kept anywhere else by GJD.

## What GJD sends, and to whom

- **The GJD authors receive nothing.** There are no analytics, no telemetry and no accounts.
- Your conversations go to Claude as usual, under [Anthropic's privacy policy](https://www.anthropic.com/legal/privacy).
- Web searches and page reads use Claude's own tools. Queries contain job titles, company names and places, not your personal details.
- The full Claude Code plugin also calls the public Greenhouse and Lever job APIs during a scan (job titles and company names only), and JobSpy only if you agree to install it.

## What GJD never does

GJD does not apply to jobs, send emails, message recruiters or employers, or fill in forms on your behalf.

## Contact

Questions or concerns: open an issue at [github.com/hellotoan1203/get-jobs-done/issues](https://github.com/hellotoan1203/get-jobs-done/issues).
