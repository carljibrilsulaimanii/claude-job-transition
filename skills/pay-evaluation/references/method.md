<!--
  method.md (pay-evaluation)
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.0)
  What:    The method for pricing a person's workload, written up from the research and
           corrections in the owner's earlier sessions (ChatGPT Dec 2025 to Mar 2026, claude.ai
           May to Sep 2026). pay_range.py implements M1-M5 and the tiers; the rest is guidance
           for gathering inputs and using the result.
-->

# Pricing a workload

The question is not "what does my title pay?" but "what would it cost to have this work done,
by people at this level, in this market?" Then: what is a fair, defensible number for one person
carrying it.

## The five methods

| | Method | What it answers | How it's used |
|---|---|---|---|
| M1 | **Sum of roles**: each role the person carries, priced as its own full-time hire | What the work is worth unbundled | The **ceiling and the argument**, never the ask. It always over-states (no one is five full-time people), and quoting it as the ask gets dismissed. |
| M2 | **One strong hire**: the primary role, at the target level, in the person's market | What one capable person doing this costs | The **anchor**. Conservative = anchor minus discounts for AI-assisted execution and company stage, when they honestly apply. |
| M3 | **Breadth**: share-weighted blend of the roles, plus 5% per extra role carried at Proficient or above (max 20%) | The premium for covering several jobs well | Supports the market tier. |
| M4 | **Bracketing**: price the role above (e.g. Director) and the role below (e.g. a specialist or contractor) | Where the person sits between them | Floor: at least near the low end of the role above, when the work overlaps it heavily. |
| M5 | **Replacement cost**: subscriptions, contractors and agencies the person stands in for | What the company avoids paying others | Context for a startup: price the role "like a mini-department". |

Three tiers come out (base pay): **conservative** (discounted anchor or bracketing floor, up to the
market low), **market** (anchor p50 to the higher of anchor p75 and breadth-with-premium),
**stretch** (the role above's band, for a title step; capped at M1).

## Inputs and the rules that keep them honest

**Workload** (workload_profile.py, then the person's review):
- Count only primary projects and recurring work, not small one-off tasks.
- Work an outside vendor or agency executes is not the person's workload, even if they manage the
  vendor (count "vendor management", not the vendor's execution): list those families in
  `vendor_handled_families`.
- Don't over-weight. Pressure-test the role split with the person ("are these really separate
  jobs, or one job with many tools?") before pricing.
- Traced hours are a floor (only work that left a digital trace). The person confirms real hours.

**Market data** (add_market_data.py): every number sourced and dated.
- Order of preference: company-specific (Glassdoor for that employer) and posted ranges for the
  same title in the same metro, then salary surveys (Glassdoor, Salary.com, Built In, Levels.fyi,
  Payscale, ZipRecruiter percentiles, Wellfound for startups), then BLS OES for the occupation and
  metro, then ranges recruiters or interviewers stated in the person's own interviews.
- Match the level. A mid-level band never stands in for a senior or director band.
- Base and total are different numbers; keep pay_type honest. Posted OTE includes commission.
- Location: use local figures when they exist; otherwise scale national figures by a metro factor
  the person agrees to (for example, a metro that runs ~5% under national = 0.95).
- Model memory is not a source. Earlier bands that came from Claude or ChatGPT training data are
  hypotheses to check, not inputs.

**Current pay**: count only what is actually paid. A bonus on paper that hasn't paid out is not
current pay. Record base, the bonus terms as written, and what was paid in the last 12 months.

**Company context** (for the discounts and the narrative): headcount, revenue range, stage. A
small company with an expanding scope supports a stage discount on the anchor; it also makes
M5 (what they'd otherwise buy) the strongest argument.

## Variable pay

- 10-20% of base, paid quarterly or semi-annually, or 0.5-1.5% of revenue the person directly
  owns, or milestone tiers.
- Tie it to what the person controls: efficiency and lift over a baseline (the prior 4-8
  cycles), conversion and revenue per unit, not total volume driven by a budget someone else
  sets.
- Always include a base-increase option next to any bonus option.

## Directional benchmarks (from earlier research, unsourced: replace with market.json data)

These came from model knowledge in earlier sessions. Use them only to sanity-check, never as an input.

| Marketing-ops / revenue-systems lead, base | Range |
|---|---|
| Small or mid company | $120-145K |
| High-growth company | $140-165K |
| Established company | $160-190K |
| Owns or influences under $3M revenue | $130-150K |
| $3-10M | $150-185K |
| $10M+ | $180-220K+ |

"Underpaid" signals: controls a budget with no bonus; drives revenue lift with no upside;
strategic work under a "manager" title; owns systems but is paid like execution staff.

## Using the result

**In a raise conversation** (inside the company):
- Lead with appreciation and the forward view: what the role now covers and what's next.
- Name the scope as roles in one ("paid media, systems and revenue partner"), with 3-5 concrete
  results. The sum of roles is the reason; the ask is the lower half of the market tier.
- Single-point-of-failure risk is real; state it once, calmly.
- Be flexible on structure (base vs variable), firm on the principle.
- Keep dollar figures out of performance and scope documents; keep the scoring structure
  separate from the pay ask.
- Name any conflict of interest yourself (for example, designing your own bonus metrics).
- Documents for leadership look forward and stand alone: no references to internal drafts,
  no internal comments, plain language.

**In a job search**: walk-away = conservative low; target = market high; stretch = the role
above, for a title step. These become the job-search skill's pay floor, target and walk-away.
