<p align="center"><img src=".claude-plugin/icon.png" alt="Get Job Done logo" width="160"></p>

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

### Use it on Claude on the web, Desktop or Cowork

No terminal? **GJD Lite** is listed in the Claude directory:

1. Open [GJD Lite in the Claude directory](https://claude.ai/plugins/id/9902cd43-3f0c-4f0d-9005-1e1f95015f2a%40anthropic-plugin-directory?via=directory) and click **Add**.
2. In **Settings → Capabilities**, turn on **Code execution** (for exact scores and salary numbers) and **Web search** (for company and salary research).
3. Start a new chat and ask in plain words:
   - attach your resume: "Build my GJD profile from this resume";
   - paste a job description: "Analyze this JD for me". At the end, GJD offers a prep plan;
   - "Help me write STAR stories for behavioral questions";
   - "Run a mock interview for round 1", or "mock the whole interview process";
   - after a real interview: "Debrief my interview", then tell it the questions you were asked;
   - attach an offer letter: "Compare this offer".
4. **Save your progress.** Claude on the web does not keep files between chats. After each step, GJD gives you a **gjd-state.json** file: download it, and attach it at the start of your next chat to pick up where you left off. Tip: work inside a **Project** called "Job search".

GJD Lite has no scripts or hooks, so Claude applies GJD's formulas itself. Its job search uses web search only; the Greenhouse, Lever and JobSpy sources need the Claude Code plugin.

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

> **Windows 11:** Smart App Control (SAC) blocks the unsigned libraries JobSpy installs (numpy, pandas, pydantic-core…), so the JobSpy part of the scan fails with "An Application Control policy has blocked this file" or an `ImportError` / DLL load error. To use JobSpy, turn SAC off in **Windows Security → App & browser control → Smart App Control settings**. On many Windows versions SAC cannot be turned back on without resetting Windows, so decide first. With SAC on, run `/gjd:scan --no-jobspy`: Google search and the Greenhouse and Lever APIs still work.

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
- **Not in Claude Code?** [GJD Lite](https://claude.ai/plugins/id/9902cd43-3f0c-4f0d-9005-1e1f95015f2a%40anthropic-plugin-directory?via=directory) (source in [`directory/`](directory/)) is the edition for the Claude directory: skills and data only, no scripts or hooks, so Claude applies the formulas itself. GJD can also be built for ChatGPT, Gemini and claude.ai with `python build.py`. Job-board scanning needs the full Claude Code plugin.

## What GJD runs and where data goes

- **Your data stays on your machine**, in `.gjd/` inside your job-search folder: profile, jobs, plans, mock sessions, stories. GJD never stores your name, email, phone, address, date of birth or ID numbers.
- **GJD never acts for you.** It does not apply to jobs, send emails, message recruiters or fill in forms.
- **Python scripts** in [`scripts/`](scripts/) do the maths (fit %, grades, plan progress, salary anchor), read Word files and check files against the [`schemas/`](schemas/). They use only the Python standard library.
- **Hooks** ([`hooks/hooks.json`](hooks/hooks.json)) run [`scripts/gjd_hook.py`](scripts/gjd_hook.py). They act only on GJD's own subagents and on files in `.gjd/`, and do nothing anywhere else:
  - before a GJD subagent reads a file: keep it inside `.gjd/` and the plugin folder;
  - before a GJD subagent fetches a web page: allow only the sites in the market packs' `webfetch_allowlist`;
  - after a file in `.gjd/` is written: check JSON files against their schema, refuse contact details in the profile, and scan job posts and web research for prompt injection;
  - when a GJD subagent finishes: check that its answer matches its schema;
  - when a session starts in a folder with a GJD profile: give Claude a short status of your search.
- **Network access**, only when you run a command that needs it:
  - Claude's own web search and web fetch, for job search, company research and salary data (fetch is limited to the allowlist above);
  - the public Greenhouse (`boards-api.greenhouse.io`) and Lever (`api.lever.co`) job APIs, from `/gjd:scan` and `/gjd:analyze`;
  - [JobSpy](https://github.com/speedyapply/JobSpy) (Indeed, LinkedIn, Google Jobs), only if you agree to install it. GJD asks first, then installs it with `pip` into its own virtual environment in the plugin data folder.
- GJD sends nothing anywhere else: no analytics, no telemetry. Details in the [privacy policy](PRIVACY.md).

## Contributing

Market packs for new countries and interview packs for new roles are the most welcome contributions. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
