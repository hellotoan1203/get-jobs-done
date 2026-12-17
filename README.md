# Get Job Done

**Get ready for the interview, then get paid what you're worth.**

Get Job Done (`gjd`) is a Claude Code plugin for the two steps that decide an offer: **preparing for the interview** and **negotiating the salary**.

```
Analyze the JD  →  Prep plan  →  Mock interviews  →  Your salary number
```

## Features

- **Job scan.** Searches job boards, company career pages and, optionally, Indeed and LinkedIn through JobSpy. Ranks results against your profile and remembers what you have already seen.
- **Honest fit check.** Paste a job description. GJD checks every requirement against your resume and shows the line that proves it, so you see what you have and what is missing.
- **Company and salary research.** Recent news, culture, red flags and market pay for the role, each with its source.
- **A prep plan built from your gaps.** 1-month, 3-month and long-term tracks, with concrete tasks for both hard and soft skills.
- **Mock interviews that score you.** A realistic interviewer for the role and the company asks one question at a time and digs into your answers. Afterwards you get a 0–4 score per skill, quoting what you said, plus tips for your role and industry.
- **Rehearse every round.** GJD maps the hiring process (from the JD, from candidate reports, or the market's usual steps) and lets you practise each round, or the whole loop, with the right interviewer.
- **Not only for engineers.** Interview know-how for software, data, architecture, DevOps, product, HR, sales, account management and accounting roles, and for banking, insurance, e-commerce, logistics, healthcare and SaaS. Other roles get general interview practice.
- **Your story bank.** Real STAR stories for behavioral questions, built from your resume and your own words, never invented.
- **A salary number you can defend.** Each mock moves your negotiation anchor, but it never drops below your walk-away number. Practice more and the number goes back up.
- **Built for your market.** Salary sources, package structure and negotiation style for each country. Packs for the US, UK, euro-area Europe, Japan, Singapore, the UAE and Vietnam; other countries work with a generic pack, and new packs are welcome.
- **Private and safe.** Your data stays on your machine. GJD never applies to jobs or sends anything for you. Hidden instructions inside job posts are detected and ignored.

## Install

In Claude Code:

```
/plugin marketplace add <github-user>/get-jobs-done
/plugin install gjd@get-job-done
```

You also need **Python 3.8+**. On Windows, install **[Git for Windows](https://git-scm.com/download/win)** as well. Your first `/gjd:profile` checks your setup and tells you what is missing.

## Usage

**1. Create your profile.**
```
/gjd:profile ~/Documents/my-resume.pdf
```
GJD reads your resume, then asks which countries you are applying to and your salary expectations for each. You can change the countries at any time:
```
/gjd:profile markets add Singapore
```

**2. Find jobs.**
```
/gjd:scan
/gjd:scan --market SG --role "Data Engineer" --remote
```
GJD searches job boards and company career pages and shows a ranked list with new postings marked. For more results from Indeed, LinkedIn and Google Jobs, let it install the optional [JobSpy](https://github.com/speedyapply/JobSpy) (Python 3.10+).

**3. Analyze a job.** Use a number from the scan, or paste any job description:
```
/gjd:analyze 3
/gjd:analyze <paste the job description>
```
You get a fit score, the company snapshot, market pay, and one of three recommendations: apply now, apply after a month of prep, or keep it as a 3-month goal.

**4. Get a prep plan.**
```
/gjd:plan <job-id>
```

**5. Build your stories** for behavioral questions:
```
/gjd:stories
```

**6. Practice.** Do 2–3 sessions a week. Type `stop` at any time.
```
/gjd:mock <plan-id>
/gjd:mock <plan-id> --round R2       # rehearse one interview round
/gjd:mock <plan-id> --round loop     # the whole process
```

**7. After a real interview**, tell GJD what you were asked:
```
/gjd:debrief <job-id>
```
Your plan and your salary anchor update, and later mocks ask questions in that company's style.

Add `--lang vi` (or any language code) to any command to switch the reply language.

**Try it** with the fictional resume and job posts in [`examples/`](examples/).

## License

MIT
