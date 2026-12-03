<!--
  README.md -- claude-job-transition
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.0)
  Lives:   Repo root (GitHub). The same text ships as skills/job-transition/GUIDE.md.
  What:    The guide to the job-transition skill and the two skills that ship with it
           (capabilities-matrix, pay-evaluation): what they do, what you need, how to install
           them, what you decide at each step, and what stays private.
  Why:     A job search built on old titles and memory undersells the work. This turns the
           record of the work itself into guides, a pay range, resumes, a portfolio and a search.
-->

# Job Transition with Claude

> **Install:** paste `Install https://github.com/carljibrilsulaimanii/claude-job-transition` into
> Claude Code. (Claude Code: follow [INSTALL.md](INSTALL.md).)

Turn the work you actually did into your next job. Claude reads the record of your work (your
Claude and ChatGPT chats, Slack or Teams, the email you sent, your calendar, your meeting
transcripts), works out what you can really do and how well, and then uses that evidence to:

1. list every build that could become a public guide, then publish **sanitized guides** of
   the ones you pick to GitHub,
2. work out **what your workload should pay**, from the roles you actually carry,
3. pick **three target roles** your evidence and the job market both support,
4. write a **master resume** and **one tailored resume per role**,
5. build a **portfolio site** that links the roles to the proof, and
6. run your **job search** with the three resumes, searching by what you can do, not by old titles.

Nothing is sent, pushed, published or applied for without your yes.

## What you need

| You need | Why | Get it |
|---|---|---|
| A paid Claude plan: **Pro ($20 a month) or higher** | includes Claude Code, which runs the skills on your computer | https://claude.ai/pricing, then the desktop app (use its **Code** tab): https://claude.ai/download |
| Python 3.9 or newer, Git, and the `openpyxl` Python package | the skills' scripts, GitHub pushes, the matrix Excel file | Claude checks and installs them with your OK during install |
| GitHub CLI `gh`, Python package `python-docx` (optional) | easiest GitHub publishing; reading .docx records | same: Claude offers them during install |
| **claude-ai-connector** skill | phases 0-2 and 4: lets Claude Code read your claude.ai chats | https://github.com/carljibrilsulaimanii/claude-code-to-claude-ai-connector |
| **capabilities-matrix** skill | phases 2, 3, 6: evidence into a skills matrix | https://github.com/carljibrilsulaimanii/claude-job-transition (skills/capabilities-matrix) |
| **pay-evaluation** skill | phase 3: what your workload should pay | https://github.com/carljibrilsulaimanii/claude-job-transition (skills/pay-evaluation) |
| **github-guide-repo** skill | phases 4-5: repo ideas list and guide repos | https://github.com/carljibrilsulaimanii/claude-code-skills (skills/github-guide-repo) |
| **job-search** skill | phases 6, 7, 9: market checks, tailoring rules, search, tracker | https://github.com/carljibrilsulaimanii/claude-job-search-indeed-linkedin |
| Optional skills | search-chat-sessions, share-skill, mindmap-3d | https://github.com/carljibrilsulaimanii/claude-code-skills, https://github.com/carljibrilsulaimanii/mindmap-3d-skill |
| A GitHub account and one way for Claude to reach it | guides and the portfolio site | the GitHub connector, the `gh` command line (https://cli.github.com), or Claude in Chrome (https://chromewebstore.google.com/detail/claude/fcoeoabgfenejglbffodgkkbkcdhcgfn) |
| Optional connectors in Claude | Slack or Teams, Gmail or Outlook, Google or Outlook calendar, Granola, Google Drive, Indeed, LinkedIn | Claude Desktop: Customize > Connectors |
| Optional exports | ChatGPT data export, Otter/Zoom/Gemini transcripts | each tool's export menu |

## Install

Open Claude Code (the **Code** tab in the Claude desktop app, or `claude` in a terminal) and
paste this one line:

```
Install https://github.com/carljibrilsulaimanii/claude-job-transition
```

Claude follows [INSTALL.md](INSTALL.md): it checks your plan, Python and the other
prerequisites, installs anything missing after you say yes, copies the three skills into
place, and sets up the other skills the phases use from GitHub. Then start a new session and
say **"Start my job transition."**

| Folder | What it does |
|---|---|
| [`skills/job-transition/`](skills/job-transition/) | The orchestrator: runs the eleven phases below, tracks progress, and checks and installs the other skills |
| [`skills/capabilities-matrix/`](skills/capabilities-matrix/) | Reads your work history and builds an evidence-backed matrix of what you can do, at what level |
| [`skills/pay-evaluation/`](skills/pay-evaluation/) | Compares your actual workload with your pay and sets a conservative, market and stretch range |

<details><summary>Installing by hand instead</summary>

With Python 3.9+ and Git installed:

```bash
git clone https://github.com/carljibrilsulaimanii/claude-job-transition.git
cd claude-job-transition
python install.py --check   # lists anything missing and the command to install it
python install.py           # copies the skills, creates config.json files, installs the other skills
```

</details>

**Staying up to date.** Fixes to these skills land on GitHub. A daily check
(`sync_skills.py`, the same idea as the job-search skill's daily sync) downloads each skill's
latest version and updates your installed copy, after backing the old one up. It never overwrites
a skill you've edited yourself; it tells you instead. Claude shows you the one command that
schedules it, and only sets it up with your yes.

## Before anything: your employer's data

If you're still employed, your work computer, accounts and work product usually belong to your
employer. Claude asks first:

- whose computer and accounts these are, and what the handbook says about personal use and
  sharing work material,
- whether you signed an IP assignment, NDA or non-compete,
- whether your employer knows you're looking (if not, the job search stays off work accounts).

What can become public is **your know-how**: how a kind of system works, the steps, the
decisions, generic code without secrets. What never leaves: customer data, credentials, account
IDs, confidential numbers, internal documents, and coworkers' names. Every guide and the
portfolio pass a scan against a private deny list you control before you're asked to approve a
push. This is not legal advice; if a clause is unclear, ask HR or a lawyer.

## The eleven phases

You can stop after any phase and pick up in a new session; Claude keeps a status file.

**0. Setup and compliance (15-30 min).** Fill in the config, run the stack check, answer the
employer questions, review the private deny list.
*You decide:* which sources Claude may read, and anything policy rules out.

**1. Harvest the evidence (30-90 min, mostly waiting).** Claude imports your ChatGPT export and
transcripts with scripts, and pages through Slack/Teams, sent email and calendar through
connectors, keeping only what *you* wrote or said, with secrets, emails and phone numbers
stripped. Default window: the last 12 months.
You get a private **Harvest Report** page: what came in from each source, month by month, the biggest threads, what was scrubbed, and any gaps.
*You decide:* the window, and channels or meetings to leave out.

**2. Capabilities matrix (the long one).** Every conversation is read once and turned into
atomic skills ("set up server-side Meta conversions from CRM workflows", not "Meta"), each with
depth, recency, hands-on or advisory, platforms and links back to the proving conversation. Out
come an Excel matrix, a searchable page and a job-search handoff. Expect roughly 15 minutes and
150K tokens per batch of 30-40 conversations; Claude gives you the estimate before it starts.
You get the matrix as a private, searchable page as well as Excel.
*You decide:* whether to read everything or a narrower slice.

**3. Pay evaluation.** From the matrix, Claude measures your workload: how your work splits
across roles, how many hours leave a trace (evenings and weekends included), and what you own
(budgets, systems, people, launches). You correct it: work a vendor executes comes out, and
nothing gets over-weighted. Claude then prices each role with sourced, dated market data at your
level and location, and runs five methods: the sum of the roles you carry (the ceiling, never
the ask), one strong hire as the anchor, a breadth premium, the roles above and below you, and
what the company would otherwise pay vendors. Out comes a conservative, market and stretch range
against what you're actually paid, a plan for a raise conversation, and the pay floor and target
for your job search. It all stays private.
The results come to you in the chat, not as a page.
*You decide:* the role split, your real hours, and what to ask for.

**4. Repo ideas list.** Before building anything, Claude lists every build that could become
a public guide: it scans all your chats and sessions (including the ChatGPT and transcript
records from phase 1), your work records, code on disk and platform audit logs, and checks
every hands-on, shipped capability in the matrix. You get the list as a private page. Each item lands in one place: ranked
candidates (by how much real build material exists), designed but never built, not repo
material, or a fold-in to a repo you already have.
You get the list as a private **Repo Ideas** page.
*You decide:* which rows become guides.

**5. Guides to GitHub.** For each row you pick, Claude writes a click-by-click README from the
real build, strips the employer out, scans it, and asks before pushing.
First, Claude asks how to reach your GitHub: the GitHub connector, the `gh` command line, or your own Chrome through Claude in Chrome (it gives you the install link if no browser is connected). You always sign in yourself.
*You decide:* each push.

**6. Three target roles.** A script ranks role families (marketing ops, RevOps, CRM architect,
GTM engineer, solutions consultant, analytics, AI implementation and more) against your matrix,
then Claude checks the top ones against live postings near you and remote: how many, what they
pay, what they ask for that you lack.
*You decide:* the three roles.

**7. Resumes.** A private master record (exact employers, titles, dates, certifications, and the
numbers you can defend), a master resume, then one tailored resume per role. Each is checked by
script: no invented employer, title or number, nothing on the deny list, your format rules.
*You decide:* every number, and anything left out.

**8. Portfolio site.** One page with your story, numbered case studies with results, the three
roles, your guides and capabilities, certifications and a contact button. The layout follows
your current site if you have one. Claude drafts it from the evidence, you fill and approve the
copy, it passes the scan, and you choose where it lives.
*You decide:* the copy, and the host.

**9. Job search.** The job-search skill takes over with your three resumes as versions: searches
by capability phrase and title on both local and remote axes, scores every posting, keeps the
tracker, and tags each card with the resume to send.
*You decide:* what to apply to, and every submit.

**10. Keep it current.** Weekly: new work into the matrix, a refreshed ideas list, new guides, new proof into the
resumes, the site re-rendered.

## Choosing a portfolio host

| Option | Cost | Custom domain | Good for |
|---|---|---|---|
| **GitHub Pages** (default) | free | free | the site lives next to your guides; Claude pushes updates |
| **Cloudflare Pages** (backup) | free, no traffic limit for this page | free | no GitHub account, or your domain is already at Cloudflare; drag the folder in at https://dash.cloudflare.com |
| Netlify | free monthly allowance | free | drag the folder in at https://app.netlify.com/drop |
| Lovable | free plan: 5 credits a day, max 30 a month, public projects | paid plans only | redesigning by chat |
| Your current builder | whatever you pay now | yes | keep your site, take the new copy |

The site the skill renders is a single self-contained page, so it works on any of them.

## What stays where

| Item | Where | Shared? |
|---|---|---|
| config.json, deny list, master record | your workspace, `private/` | never |
| Harvested sources, the matrix corpus | your workspace and the matrix run folder | never; delete after the matrix is built if you like |
| Matrix, roles, resumes | your workspace | you decide |
| Pay evaluation | your workspace, `private/pay/` | never, unless you choose |
| Guides | public GitHub repos | yes, after the scan and your yes |
| Portfolio | your chosen host | yes, after the scan and your yes |

## Ask Claude

- "Start my job transition." / "Where am I in my job transition?"
- "Harvest my Slack and sent email for the last 6 months."
- "Refresh my repo ideas list." / "Which of my builds could be GitHub guides?"
- "What should my workload pay?" / "Am I underpaid?"
- "What three roles should I go for?"
- "Write the three resumes." / "Check this resume."
- "Build my portfolio like my current site."
- "Run the job search with my three resumes."
