# Get Job Done

**Get ready for the interview, then get paid what you're worth.**

Get Job Done (`gjd`) is a Claude Code plugin for the two steps that decide an offer: **preparing for the interview** and **negotiating the salary**.

```
Analyze the JD  →  Prep plan  →  Mock interviews  →  Your salary number
```

## Features

- **Honest fit check.** GJD checks every requirement in a job description against your resume and shows the line that proves it.
- **Company and salary research.** Recent news, red flags and market pay for the role, each with its source.
- **A prep plan built from your gaps.** 1-month, 3-month and long-term tracks for hard and soft skills.
- **Mock interviews that score you.** A realistic interviewer asks one question at a time, digs into your answers, then scores each skill 0–4 and quotes what you said.
- **Rehearse every round.** From the recruiter call to the final round, with the right interviewer for each.
- **Your story bank.** Real STAR stories for behavioral questions, built from your own experience.
- **A salary number you can defend.** Every mock updates your negotiation anchor. It never drops below your walk-away number.
- **Job scan, tailored CV, offer comparison.** Find jobs, tailor your CV without inventing anything, and compare offers.
- **For many roles and countries.** Engineering, data, product, HR, sales, account management and accounting; the US, UK, Europe, Japan, Singapore, the UAE and Vietnam, with a general fallback for everything else.
- **Private and safe.** Your data stays on your machine. GJD never applies or sends anything for you, and it ignores hidden instructions in job posts.

## Install

**Before you start**, install:
- [Claude Code](https://claude.com/claude-code)
- **Python 3.8 or later**
- On Windows, also **[Git for Windows](https://git-scm.com/download/win)**

Then, in Claude Code:

```
/plugin marketplace add hellotoan1203/get-jobs-done
/plugin install gjd@get-job-done
```

## Getting started

This guide takes you from your resume to a salary number. Each step takes a few minutes.

### 1. Make a folder for your job search

GJD keeps everything in a `.gjd/` folder inside the folder where you open Claude Code. Use one folder for your whole search:

```
mkdir job-search
cd job-search
claude
```

### 2. Create your profile

```
/gjd:profile ~/Documents/my-resume.pdf
```

PDF, Word (`.docx`), Markdown and plain text all work. GJD first checks that Python and the rest of your setup work, and tells you how to fix anything missing. Then it reads your resume and asks a few questions:
- **Where you apply.** Countries or cities, for example "Dubai and Singapore".
- **Your salary.** A walk-away minimum and a target for each country.
- **Your languages.** The language GJD should reply in.

Check the summary it shows, then confirm. Your contact details are never stored.

You can change the countries later, for example `/gjd:profile markets add Japan`.

### 3. Find a job

Paste a job description you already have, or let GJD search:

```
/gjd:scan
```

You get a ranked list of recent postings, with new ones marked. The first time, GJD offers to install [JobSpy](https://github.com/speedyapply/JobSpy) for results from Indeed, LinkedIn and Google Jobs. You can say no; the scan still works.

### 4. Analyze the job

Use a number from the scan, or paste the job description:

```
/gjd:analyze 3
```

You get:
- **Your fit**, as a percentage, with the resume line behind every requirement.
- **A recommendation**: apply now, apply after a month of prep, or keep the job as a 3-month goal.
- **The company**: key facts, recent news and red flags, with links.
- **Market pay** for the role and how this job compares.
- **The interview process** you can expect.

### 5. Get your prep plan

At the end of the analysis, GJD asks whether to build your prep plan. Say yes, or build it later:

```
/gjd:plan <job-id>
```

The plan lists what to work on in the first month, in three months and beyond, with concrete tasks and hours per week. It also lists the interview rounds and what each round tests.

### 6. Write your stories

Most interviews ask "Tell me about a time when…". Prepare your answers once:

```
/gjd:stories
```

GJD drafts 6–8 stories from your resume and asks you to fill in the details, one story at a time. It never adds facts you did not give it.

### 7. Practise with mock interviews

```
/gjd:mock <plan-id>
```

The interviewer asks one question at a time and follows up on your answers. Type `stop` whenever you want to end. Afterwards you see:
- a score per question, with a quote from your answer and what was missing;
- tips for your role and industry;
- your updated salary anchor.

To rehearse a specific round, or the whole process:

```
/gjd:mock <plan-id> --round R2
/gjd:mock <plan-id> --round loop
```

Two or three sessions a week work best. As your scores improve, your salary anchor goes back up.

### 8. After each real interview

```
/gjd:debrief <job-id>
```

Tell GJD what you were asked and how you answered. You agree on the scores together. Your plan and salary anchor update, and later mocks ask questions in the same style.

### 9. When you apply and get offers

- **Tailor your CV:** `/gjd:tailor <job-id>` reorders and rewrites your resume for the job, using only what is in it. You review every change.
- **Compare offers:** `/gjd:offer offer-letter.pdf` breaks the offer down, compares it with your anchor and your minimum, and gives you talking points for the negotiation. You write and send the reply yourself.

## Tips

- **Reply language:** add `--lang vi` (or any language code) to any command.
- **Try it first** with the fictional resume and job posts in [`examples/`](examples/):
  `/gjd:profile examples/resume.md`, then `/gjd:analyze examples/jd-solution-architect-dubai.md`.
- **Several similar jobs?** `/gjd:plan --all` builds one plan that covers the skills most of them need.
- **Not in Claude Code?** GJD can also be built for ChatGPT, Gemini and claude.ai with `python build.py`. Job scan needs Claude Code.

## Contributing

Market packs for new countries and interview packs for new roles are the most welcome contributions. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
