---
name: pay-evaluation
description: Evaluate a person's current workload against their current pay and determine what their pay range should be, from evidence. Measures the workload from the capabilities matrix (role mix, traced hours, scope signals), prices each role with sourced and dated market data (surveys, posted ranges, BLS, interview ranges) at the right level and location, runs five methods (sum of roles as the ceiling, one strong hire as the anchor, breadth premium, bracketing between the roles above and below, replacement cost), and produces conservative / market / stretch tiers, variable-pay options, the gap to current pay as actually paid, a raise-conversation plan and the job-search walk-away and target. Use whenever the person asks "am I underpaid", "what should I be paid", "what's my workload worth", "how much should I ask for", prepares a raise or comp conversation, a job-search pay floor, or a counter-offer. Works after the capabilities-matrix skill; job-transition runs it as phase 3.
---

<!--
  SKILL.md (pay-evaluation)
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.0)
  What:    Workload -> market -> pay range. The method (references/method.md) is the one the
           owner worked out in earlier sessions, with his corrections built in.
-->

# Pay evaluation

PAY = a private folder for this person's pay work (job-transition uses `WS/private/pay/`;
otherwise ask, and keep it out of anything synced or shared). RUN = the capabilities-matrix run.
SKILL = this folder. Pay data is sensitive: nothing here is published, sent or shared without
the person's explicit yes, and never to the employer as a file unless they choose.

Read `references/method.md` before step 1. It holds the method and the rules that keep it honest.

## 1. Workload

```bash
python -I SKILL/scripts/workload_profile.py --run RUN --out PAY/workload.json --months 12
```

It splits the last 12 months of evidence into role families (job-transition's
`role_families.json`), measures traced activity (active hours per week, evenings, weekends) from
every timestamp in the corpus, and pulls scope signals (people directed, budgets, revenue, systems
owned, launches, on-call, vendors) with the lines that prove them.

Then review it **with the person**, because the matrix can't know these:
- Which families are really separate jobs, and which are one job with many tools (don't over-weight).
- Which work a vendor or agency executes (it goes in `vendor_handled_families`; managing the vendor stays).
- Real weekly hours (traced hours are a floor).
- Only primary projects and recurring work count.

If the matrix is only partly read, say which sources are thin; the role mix will shift as more is read.

## 2. Current pay and context

Write `PAY/pay_inputs.json` with the person (ask; never infer pay from documents without confirming):

```json
{"current": {"base": 0, "bonus_terms": "", "bonus_paid_last_12m": 0, "title": "", "since": "YYYY-MM-DD"},
 "history": [{"date": "YYYY-MM-DD", "base": 0, "note": ""}],
 "location": "City, ST", "location_factor": 1.0, "target_level": "senior",
 "discounts": {"ai_execution_pct": 0, "company_stage_pct": 0},
 "vendor_handled_families": [], "exclude_families": [],
 "role_above": {"family": "", "title": "", "level": "director"},
 "role_below": {"title": "", "annual": 0},
 "company": {"headcount": 0, "revenue_range": "", "stage": "", "revenue_owned_annual": null},
 "replaced_services": [{"what": "", "monthly_cost": 0, "source": ""}],
 "confirmed_hours_per_week": null}
```

Current pay counts only what is actually paid. Discounts are 0 unless the person agrees they apply
(AI-assisted execution genuinely shortens the work; an early-stage company genuinely pays less).

## 3. Market data

For every carried role (share >= 10% after exclusions), the role above and, if useful, the role
below: gather 3+ sourced points at the right level, local and national:
- WebSearch the salary surveys (Glassdoor, Salary.com, Built In, Levels.fyi, Payscale, ZipRecruiter,
  Wellfound for startups) and BLS OES for the metro. Read the page; a search snippet is not a source.
- Posted ranges from the job-search tools (Indeed, LinkedIn) for the role's titles in the metro and
  remote, last 60 days; one point per posting with its url.
- Ranges recruiters or interviewers stated in the person's own interviews (transcripts), kind `interview`.

Save through the gate, then check coverage:
```bash
python -I SKILL/scripts/add_market_data.py --out PAY/market.json --file <points.json>
python -I SKILL/scripts/add_market_data.py --out PAY/market.json --summary
```

## 4. Range

```bash
python -I SKILL/scripts/pay_range.py --folder PAY
```

Writes `PAY/pay_report.md` and `pay_report.json`: the role table, the five methods, three tiers
with the change from current base, variable-pay options, the raise ask and the job-search numbers,
"check before using" notes and every source. Clear every note (missing data, anchor fallback,
missing director data) before the person relies on it; rerun after adding data.

## 5. Use it

- Present the findings in the chat, not as a page or artifact (pay figures stay private): the role
  mix, the three tiers next to current base, the raise ask and the job-search floor, each in plain
  language, then any open "check before using" notes. The report files stay in PAY for reference.
  The sum of roles is the argument, not the ask.
- **Raise conversation**: draft talking points per method.md (forward-looking, roles-in-one with
  3-5 results, base-increase option always present, ask in the lower half of the market tier, no
  dollar figures in scope documents). Draft only; the person sends nothing through Claude without
  saying so.
- **Job search**: give the job-search skill the walk-away (conservative low), target (market high)
  and stretch; it saves them as the person's pay rules.
- Rerun after a role change, a new offer or interview range, or every quarter while searching.

## Files

| File | What |
|---|---|
| `scripts/workload_profile.py` | role mix, traced intensity, scope signals from the matrix run |
| `scripts/add_market_data.py` | the gate for sourced market points; `--summary` coverage |
| `scripts/pay_range.py` | five methods, three tiers, report |
| `references/method.md` | the method, input rules, variable pay, framing |
