"""
pay_range.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the pay-evaluation skill (scripts/pay_range.py). Run with Python 3:
           python -I pay_range.py --folder <pay folder>
         reads <pay folder>/workload.json, market.json and pay_inputs.json, writes
         pay_report.json and pay_report.md there.
What:    Turns the measured workload and sourced market data into a pay range, using the method
         the owner worked out in earlier sessions (references/method.md):
           M1 Sum of roles        each role carried, priced as its own full-time hire: the CEILING
                                  and the argument, never the ask
           M2 One strong hire     the primary role at the target level in the person's market:
                                  the ANCHOR; conservative = anchor minus AI-execution and
                                  company-stage discounts
           M3 Breadth             share-weighted blend of the roles carried, plus a premium for
                                  each extra role carried at Proficient or above (5% each, max 20%)
           M4 Bracketing          the role above (low end) and the role below: pay sits at least
                                  near the low end of the role above
           M5 Replacement cost    subscriptions, contractors and agencies the person stands in for
           Variable pay           10-20% of base, or 0.5-1.5% of revenue the person owns
         and turns those into three tiers (conservative, market, stretch), compares them with
         current pay as actually paid, and drafts the internal ask and the job-search numbers.
Why:     One number argued from one method is easy to dismiss. Several methods that agree,
         each line sourced, with the person's own corrections built in (no over-weighting, no
         vendor work counted, the sum of roles as a ceiling only), hold up in the room.
"""
import argparse, json, os, sys
from datetime import date

LEVEL_ORDER = ["junior", "mid", "senior", "lead", "director", "head"]


def money(x):
    return "n/a" if x is None else f"${x:,.0f}"


def rng(a, b):
    return f"{money(a)} to {money(b)}"


def pct(values, q):
    if not values:
        return None
    v = sorted(values)
    k = (len(v) - 1) * q
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def band(points, family, level, location_factor, pay_type="base", exact=False):
    """p25/p50/p75 of base figures for one family at one level, local data unadjusted and national
    data scaled by the location factor. Falls back to level 'unknown' figures, never to other
    levels (a mid-level band must not stand in for a director band). exact=True: no fallback."""
    ps = [p for p in points if p["family"] == family and p["pay_type"] == pay_type]
    at_level = [p for p in ps if p.get("level") == level]
    if not at_level and not exact:
        at_level = [p for p in ps if p.get("level") == "unknown"]
    if not at_level:
        return None
    vals = []
    for p in at_level:
        f = 1.0 if p.get("local") or p.get("location_scope") == "local" else location_factor
        vals.append(p["mid_annual"] * f)
        for k in ("low_annual", "high_annual"):
            if p.get(k):
                vals.append(p[k] * f)
    return {"p25": pct(vals, 0.25), "p50": pct(vals, 0.5), "p75": pct(vals, 0.75), "n_points": len(at_level),
            "sources": sorted({p["source"] for p in at_level})}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    ap.add_argument("--min-share", type=float, default=0.10, help="a role counts as carried at this share of the work")
    args = ap.parse_args()
    F = args.folder
    wl = json.load(open(os.path.join(F, "workload.json"), encoding="utf-8"))
    mk = json.load(open(os.path.join(F, "market.json"), encoding="utf-8"))["points"]
    pi = json.load(open(os.path.join(F, "pay_inputs.json"), encoding="utf-8"))
    level = pi.get("target_level", "senior")
    lf = float(pi.get("location_factor", 1.0))
    disc = pi.get("discounts", {})
    ai_d, stage_d = float(disc.get("ai_execution_pct", 0)) / 100, float(disc.get("company_stage_pct", 0)) / 100
    excluded = set(pi.get("exclude_families", [])) | set(pi.get("vendor_handled_families", []))

    # ---- workload: drop excluded and vendor-run work, renormalize, keep carried roles
    mix = [m for m in wl["role_mix"] if m["family"] not in excluded]
    tot = sum(m["share"] for m in mix) or 1
    for m in mix:
        m["share"] = m["share"] / tot
    carried = [m for m in mix if m["share"] >= args.min_share]
    if not carried:
        sys.exit("No role reaches --min-share after exclusions; lower it or check workload.json.")
    primary = carried[0]["family"]

    bands = {m["family"]: band(mk, m["family"], level, lf) for m in carried}
    missing = [f for f, b in bands.items() if not b]
    notes = []
    if missing:
        notes.append("No market data yet for: " + ", ".join(missing) + ". Gather it (SKILL.md step 3) before trusting the totals.")

    # M1 sum of roles: ceiling, only meaningful when every carried role is priced
    m1 = sum(b["p50"] for b in bands.values() if b) if not missing else None
    if missing:
        notes.append(f"M1 (sum of roles) needs all {len(carried)} carried roles priced; {len(carried) - len(missing)} are.")
    # M2 one strong hire: anchor = the largest carried role that has market data
    anchor = next((m["family"] for m in carried if bands.get(m["family"])), None)
    if anchor and anchor != primary:
        notes.append(f"The largest role ({primary}) has no market data, so the anchor is {anchor}. Price {primary} and rerun.")
    pb = bands.get(anchor) if anchor else None
    m2 = None
    if pb:
        m2 = {"role": anchor, "p50": pb["p50"], "p75": pb["p75"], "conservative": pb["p50"] * (1 - ai_d - stage_d)}
    # M3 breadth
    priced = [(m["share"], bands[m["family"]]["p50"]) for m in carried if bands.get(m["family"])]
    m3 = None
    if priced:
        s = sum(sh for sh, _ in priced)
        blend = sum(sh * v for sh, v in priced) / s
        prem = min(0.20, 0.05 * max(0, len(carried) - 1))
        m3 = {"blend": blend, "premium_pct": prem * 100, "with_premium": blend * (1 + prem)}
    # M4 bracketing
    m4 = None
    above, below = pi.get("role_above") or {}, pi.get("role_below") or {}
    ab = band(mk, above["family"], above.get("level", "director"), lf, exact=True) if above.get("family") else None
    if above.get("family") and not ab:
        notes.append(f"No {above.get('level', 'director')}-level market data for the role above ({above.get('title', above['family'])}); "
                     "add points at that level for the bracketing floor and the stretch tier.")
    if ab or below.get("annual"):
        m4 = {"above_title": above.get("title", above.get("family")), "above_p25": ab["p25"] if ab else None,
              "above_p50": ab["p50"] if ab else None, "above_p75": ab["p75"] if ab else None,
              "below_title": below.get("title"), "below_annual": below.get("annual"),
              "floor": ab["p25"] if ab else None}
    # M5 replacement cost
    svc = pi.get("replaced_services", [])
    m5 = {"annual": sum(float(s.get("monthly_cost", 0)) * 12 + float(s.get("annual_cost", 0)) for s in svc),
          "items": svc} if svc else None

    # ---- tiers
    cons_low = max(v for v in [m2 and m2["conservative"], m4 and m4["floor"]] if v) if (m2 or (m4 and m4["floor"])) else None
    market_low = max(v for v in [m2 and m2["p50"], m3 and m3["blend"]] if v) if (m2 or m3) else None
    market_high = max(v for v in [m2 and m2["p75"], m3 and m3["with_premium"]] if v) if (m2 or m3) else None
    if m4 and m4.get("above_p50") and (not market_high or m4["above_p50"] >= market_low):
        stretch = (max(m4["above_p50"], market_high or 0), max(m4["above_p75"], market_high or 0))
    elif market_high:
        stretch = (market_high, market_high * 1.12)
        if m4 and m4.get("above_p50"):
            notes.append("The role-above band came out below the market tier; check its level and sources.")
    else:
        stretch = (None, None)
    if m1 and stretch[1] and stretch[1] > m1:
        stretch = (min(stretch[0], m1), m1)
        notes.append("Stretch capped at the sum of roles (M1).")
    tiers = {"conservative": (cons_low, market_low), "market": (market_low, market_high), "stretch": stretch}

    cur = pi.get("current", {})
    base = cur.get("base")
    paid_bonus = cur.get("bonus_paid_last_12m", 0) or 0
    current_actual = (base or 0) + paid_bonus
    gap = {k: (None if not (v[0] and base) else v[0] - base) for k, v in tiers.items()}
    var_pct = (0.10, 0.20)
    rev = pi.get("company", {}).get("revenue_owned_annual")
    variable = {"pct_of_base": [market_low * var_pct[0] if market_low else None, market_low * var_pct[1] if market_low else None],
                "pct_of_owned_revenue": [rev * 0.005, rev * 0.015] if rev else None}
    hours = pi.get("confirmed_hours_per_week")
    if hours and hours > 45:
        notes.append(f"Confirmed {hours} hours/week is above a 40-45 hour job; say so as scope, not as overtime pay.")

    report = {"built": date.today().isoformat(), "target_level": level, "location": pi.get("location"),
              "location_factor": lf, "primary_role": primary,
              "carried_roles": [{"family": m["family"], "share": round(m["share"], 3), "band": bands.get(m["family"])} for m in carried],
              "excluded": sorted(excluded), "methods": {"M1_sum_of_roles": m1, "M2_one_strong_hire": m2, "M3_breadth": m3,
                                                       "M4_bracketing": m4, "M5_replacement_cost": m5},
              "tiers": {k: list(v) for k, v in tiers.items()}, "current": cur, "current_actually_paid": current_actual,
              "gap_to_tier_low": gap, "variable_pay": variable, "notes": notes,
              "intensity": wl.get("intensity", {}), "confirmed_hours_per_week": hours}
    json.dump(report, open(os.path.join(F, "pay_report.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    # ---- markdown
    L = [f"# Pay evaluation", "", f"Built {report['built']}. Target level: {level}. Location: {pi.get('location', 'n/a')} "
         f"(factor {lf} applied to national figures).", "",
         "## Current pay", "",
         f"Base {money(base)}" + (f", title {cur.get('title')}" if cur.get("title") else "") +
         f". Bonus actually paid in the last 12 months: {money(paid_bonus)}. Counted as current pay: {money(current_actual)}.", "",
         "## Workload", "", "| Role carried | Share of the work | Market base p25 to p75 | Points |", "|---|---|---|---|"]
    for m in carried:
        b = bands.get(m["family"])
        L.append(f"| {m['family']} | {m['share'] * 100:.0f}% | {rng(b['p25'], b['p75']) if b else 'no data yet'} | {b['n_points'] if b else 0} |")
    it = wl.get("intensity", {})
    L += ["", f"Traced activity: median {it.get('median_active_hours_per_week')} active hours a week "
          f"(busiest weeks {it.get('p90_active_hours_per_week')}), {it.get('evening_share', 0) * 100:.0f}% evenings, "
          f"{it.get('weekend_share', 0) * 100:.0f}% weekends." + (f" Confirmed hours: {hours} a week." if hours else ""),
          "" if not excluded else f"Left out of the workload (vendor-run or excluded): {', '.join(sorted(excluded))}.", "",
          "## Five methods", "", "| Method | Result | How to use it |", "|---|---|---|",
          f"| M1 Sum of roles | {money(m1)} | Ceiling and argument only, never the ask |",
          f"| M2 One strong hire ({m2['role'] if m2 else primary}) | {rng(m2['p50'], m2['p75']) if m2 else 'n/a'}; conservative {money(m2['conservative']) if m2 else 'n/a'} | The anchor |",
          f"| M3 Breadth | blend {money(m3['blend']) if m3 else 'n/a'}, with {m3['premium_pct']:.0f}% premium {money(m3['with_premium']) if m3 else 'n/a'} | Market tier support |" if m3 else "| M3 Breadth | n/a | |",
          f"| M4 Bracketing | above: {m4['above_title'] if m4 else 'n/a'} {rng(m4['above_p25'], m4['above_p75']) if m4 and m4.get('above_p25') else ''}; below: {m4['below_title'] if m4 else ''} {money(m4['below_annual']) if m4 and m4.get('below_annual') else ''} | Floor: at least the low end of the role above |" if m4 else "| M4 Bracketing | not set | add role_above / role_below |",
          f"| M5 Replacement cost | {money(m5['annual']) if m5 else 'n/a'} a year | What the company avoids paying others |", "",
          "## Recommended range (base)", "", "| Tier | Range | Change from current base |", "|---|---|---|"]
    for k in ("conservative", "market", "stretch"):
        lo, hi = tiers[k]
        L.append(f"| {k.title()} | {rng(lo, hi)} | {('+' + money(gap[k])) if gap[k] and gap[k] > 0 else money(gap[k])} |")
    L += ["", f"Variable pay: {rng(*variable['pct_of_base'])} a year at 10-20% of the market-tier base"
          + (f", or {rng(*variable['pct_of_owned_revenue'])} at 0.5-1.5% of owned revenue" if variable["pct_of_owned_revenue"] else "")
          + ". Tie it to efficiency and lift over a baseline, not to volume someone else's budget drives.", "",
          "## Using it", "",
          f"- **Raise conversation:** ask within the lower half of the market tier ({rng(market_low, (market_low + market_high) / 2 if market_low and market_high else None)}), "
          "always with a base increase as one option. Keep the sum of roles as the reason, not the number.",
          f"- **Job search:** walk-away {money(cons_low)} base, target {money(market_high)}, stretch {rng(*stretch)} for a title step up.",
          "- Every figure traces to a sourced market point (market.json) or the person's own records.", ""]
    if notes:
        L += ["## Check before using", ""] + [f"- {n}" for n in notes] + [""]
    L += ["## Sources", ""]
    for p in mk:
        L.append(f"- {p['family']}: {p['title']} ({p.get('level')}, {p['location']}, {p['pay_type']}) "
                 f"{rng(p.get('low_annual'), p.get('high_annual')) if p.get('low_annual') else money(p['mid_annual'])}: "
                 f"{p['source']}, {p['date']}" + (f", {p['url']}" if p.get("url") else ""))
    open(os.path.join(F, "pay_report.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L[:60]))
    print(f"\nWrote {os.path.join(F, 'pay_report.md')} and pay_report.json")


if __name__ == "__main__":
    main()
