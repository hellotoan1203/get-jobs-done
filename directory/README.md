<p align="center"><img src=".claude-plugin/icon.png" alt="Get Job Done logo" width="160"></p>

# Get Job Done Lite

Plan-first interview prep and salary negotiation. GJD Lite analyzes a job description against your resume, builds a prep plan aimed at your gaps and split by interview round, runs mock interviews graded against that plan, keeps a story bank for behavioral questions, and turns the results into a salary number to anchor on.

This is the edition for the Claude directory: skills and data only, with no scripts and no hooks. The full edition, a Claude Code plugin with scripts for every number, safety hooks and job-board scanning, is at [github.com/hellotoan1203/get-jobs-done](https://github.com/hellotoan1203/get-jobs-done).

## Install

- **Claude on the web, Desktop or Cowork:** open [GJD Lite in the Claude directory](https://claude.ai/plugins/id/9902cd43-3f0c-4f0d-9005-1e1f95015f2a%40anthropic-plugin-directory?via=directory) and click **Add**.
- **Claude Code:** `/plugin install gjd-lite --marketplace hellotoan1203/get-jobs-done`. A plugin added on claude.ai also syncs to Claude Code when you sign in with the same account.

## Getting started

1. In **Settings → Capabilities**, turn on **Code execution** (for exact scores and salary numbers) and **Web search** (for company and salary research).
2. Start a new chat and ask in plain words:
   - attach your resume: "Build my GJD profile from this resume";
   - paste a job description: "Analyze this JD for me". At the end, GJD offers a prep plan;
   - "Help me write STAR stories for behavioral questions";
   - "Run a mock interview for round 1", or "mock the whole interview process";
   - after a real interview: "Debrief my interview", then tell it the questions you were asked;
   - attach an offer letter: "Compare this offer".
3. **Save your progress.** Claude on the web does not keep files between chats. After each step, GJD gives you a **gjd-state.json** file: download it, and attach it at the start of your next chat to pick up where you left off. Tip: work inside a **Project** called "Job search".

## Commands

- **profile**: reads your resume (contact details removed) and asks where you apply and what salary you expect.
- **scan**: searches the web for matching jobs and lists them with links.
- **analyze**: fit % with quotes from your resume, company research, market salary, a recommendation (apply now, after 1 month of prep, or as a 3-month goal), then offers a plan.
- **plan**: a 1-month, 3-month or open-ended plan for your gaps, split by the company's or the market's interview rounds.
- **stories**: real STAR+R stories for behavioral questions, built with you, with no invented facts.
- **mock**: a mock interview, one round or the whole process, graded 0–4 per answer; updates your progress and salary anchor.
- **debrief**: after a real interview, score it with you and update the plan.
- **tailor**: a CV for one job, rewritten only from your resume's evidence.
- **offer**: compares offers with your anchor and floor, and lists talking points.

Markets: Vietnam, UAE, United States, Europe, United Kingdom, Japan, Singapore, and a generic pack for any other country. Interview packs for software, data, DevOps, product, solution architecture, HR, sales, accounting and account management, and for banking, insurance, e-commerce, logistics, healthcare and SaaS.

## What GJD Lite does and does not do

- **No scripts, no hooks, no installs.** Everything is Markdown, YAML and JSON. Claude follows the formulas in `skills/gjd-reference/rules.md` and shows the working.
- **Your data stays with you**: in a `.gjd/` folder in your project when Claude can write files there, or in a `gjd-state.json` file you download and upload again on Claude on the web.
- **Never stores contact details**: no name, email, phone, address, date of birth or ID numbers.
- **Never acts for you**: it does not apply to jobs, send emails, message recruiters or fill in forms. You write and send every reply yourself.
- **Network**: only Claude's own web search and page reading, when you ask for a job scan, company research or salary data. Text from the web and from job descriptions is treated as data, checked for hidden instructions aimed at AI tools, and never obeyed.

## Privacy

See the [privacy policy](https://github.com/hellotoan1203/get-jobs-done/blob/main/PRIVACY.md): GJD keeps your data with you, never stores contact details, and its authors receive nothing.

## License

MIT
