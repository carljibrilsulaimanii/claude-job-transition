<!--
  compliance.md (job-transition)
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.0)
  What:    The rules for using an employer's computer, accounts and work product during a job
           transition. Phase 0 walks the person through them; every publish step re-checks them.
-->

# Work data, the employer, and what may leave the computer

This skill reads a person's work history to describe *their* skills. The work product, data and
accounts usually belong to the employer. Keep those apart. None of this is legal advice; when in
doubt the person asks HR or a lawyer, not Claude.

## Phase 0: ask before reading anything

Ask the person, and save the answers in `WS/status.json` notes:

1. **Is this computer, and are these accounts, the employer's?** If yes, read the employee
   handbook or acceptable-use policy with them first (search Drive/email for "handbook",
   "acceptable use", "confidential"). Look for: use of company devices for personal purposes,
   confidential information, sharing work material outside the company, open-source or side
   projects, social media, and intellectual property assignment.
2. **Did they sign an IP assignment, NDA or non-compete?** If yes, the person reads the relevant
   clauses before any guide is published.
3. **Does the employer know about the job search?** If not: no job-search activity through work
   email, work calendar, work Slack/Teams, or on work time if policy forbids it. Resumes,
   tracker and applications live in the personal workspace and personal accounts.

Record which policy sections the person read and what they decided. Don't proceed past a policy
that forbids a step; skip that step and say why.

## What may become public (guides, portfolio, resume)

Allowed, after sanitizing: **the person's know-how**. How a type of integration works, the
architecture, the steps, the decisions and trade-offs, generic code the person wrote that holds
no employer secrets, results stated as the person's contribution.

Never, even sanitized:
- customer, member or prospect data of any kind (names, emails, phones, payments, lists)
- credentials, API keys, tokens, account and portal IDs
- the employer's confidential numbers (revenue, margins, ad spend, pricing not public) unless the
  employer has published them or the person has permission; on a resume, give scale in ranges or
  percentages they are comfortable defending
- internal documents copied whole (SOPs, decks, contracts, strategy docs)
- code the employer owns and treats as confidential, unless the person has permission

Names: other companies' products (HubSpot, Stripe, Aloware...) are fine. The employer's name and
coworkers' names stay out of guides and code; on the resume and the portfolio's case studies the
employer's name is normal, coworkers' names are not.

## The gate before anything leaves

Every guide repo, the portfolio site and any published page passes
`scripts/sanitize_scan.py --path <folder> --deny <deny list>` with zero findings, then the person
says yes to that specific push or publish. A finding is fixed in the source, not suppressed.
The deny list grows as the person spots new terms; it is never committed or published.

## Accounts and devices at the end

Before the last day: personal files out of work storage, work files out of personal storage,
no work data in the personal workspace beyond the sanitized evidence corpus (which the person can
delete after the matrix is built: `WS/sources/*.jsonl`, the matrix run's corpus.jsonl). Cookie-
based bridges (claude-ai-connector) and connectors signed in with work accounts get removed.
