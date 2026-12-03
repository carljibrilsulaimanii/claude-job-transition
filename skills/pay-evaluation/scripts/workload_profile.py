"""
workload_profile.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the pay-evaluation skill (scripts/workload_profile.py). Run with Python 3:
           python -I workload_profile.py --run <capabilities-matrix run> --out <pay folder>/workload.json
                    [--months 12] [--tz America/New_York] [--families <role_families.json>]
What:    Measures the person's current workload from the evidence the capabilities-matrix skill
         already gathered:
           1. Role mix: how the last N months of evidenced work splits across role families
              (the same families job-transition's pick_roles.py uses), weighted by depth and by
              conversation count, so "I do the job of three people" becomes a measured split.
           2. Intensity: from every timestamped record in the corpus (Claude Code sessions,
              claude.ai and ChatGPT chats, Slack/email/calendar records): active days per week,
              active hours per week (clock hours with any activity), and the share of activity in
              evenings (after 6 PM, before 8 AM local) and on weekends. These are proxies, not
              timesheets: they count only work that left a trace. The person confirms real hours.
           3. Scope signals pulled from evidence text: people directed, budgets and spend,
              systems owned, launches, on-call/day-of duties; each with the proving lines.
         Writes workload.json and prints a summary.
Why:     Pay is set for a job title; workload is what a person actually carries. A pay range
         argued from measured scope (a role mix, the hours, what they own) holds up in a raise
         conversation and anchors the job search's pay floor.
"""
import argparse, json, os, re, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
LEVEL_W = {"Expert": 5.0, "Advanced": 4.0, "Proficient": 3.0, "Working": 1.5, "Exposure": 0.5}
SCOPE = {
    "people directed": r"\b(manag\w*|direct\w*|supervis\w*|lead\w*|train\w*|onboard\w*)\b.{0,40}\b(team|teammates?|reps?|builders?|staff|contractors?|agency|interns?)\b",
    "budget or spend": r"\$\s?\d[\d,.]*\s?(k|m|million|thousand)?\b.{0,40}\b(spend|budget|ad spend|invoice|media)\b|\b(spend|budget)\b.{0,40}\$\s?\d",
    "revenue owned or influenced": r"\b(revenue|sales|roas|purchases?|tickets? sold|pipeline)\b.{0,40}\$\s?\d|\$\s?\d[\d,.]*\s?(k|m)?\b.{0,30}\b(revenue|in sales)\b",
    "systems owned": r"\b\d{2,5}\s+(workflows?|automations?|pages?|forms?|custom objects?|properties|integrations?|repos?)\b",
    "launches and events": r"\b(launch\w*|go[- ]live|summit|cutover|migration)\b",
    "on-call / day-of support": r"\b(day[- ]of|on[- ]call|point of contact|incident|outage|after hours|overnight|weekend)\b",
    "vendors managed": r"\b(vendor|agency|consultant|account manager|support ticket|csm)\b",
}


_TZ = []


def tz():
    """The person's time zone. Windows Python often lacks the tz database (no tzdata package);
    then use the computer's own local zone, which follows daylight saving correctly."""
    if not _TZ:
        try:
            _TZ.append(ZoneInfo(ARGS.tz) if ZoneInfo else None)
        except Exception:
            _TZ.append(None)
    return _TZ[0]


def local(d):
    z = tz()
    return d.astimezone(z) if z else d.astimezone()


def parse_ts(s):
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return local(d)
    except Exception:
        return None


def message_times(path):
    """Per-message timestamps from a Claude Code transcript (user messages only)."""
    out = []
    for line in open(path, encoding="utf-8", errors="ignore"):
        if '"type":"user"' not in line and '"type": "user"' not in line:
            continue
        m = re.search(r'"timestamp":"([^"]+)"', line)
        if m and '"isMeta":true' not in line and "tool_result" not in line[:2000]:
            out.append(m.group(1))
    return out


def main():
    global ARGS
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="capabilities-matrix run folder (corpus.jsonl, matrix.json, evidence.jsonl)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--months", type=int, default=12)
    ap.add_argument("--tz", default="America/New_York")
    ap.add_argument("--families", default=os.path.join(HOME, ".claude", "skills", "job-transition", "references", "role_families.json"))
    ARGS = ap.parse_args()
    now = local(datetime.now(timezone.utc))
    since = now - timedelta(days=30.44 * ARGS.months)

    # ---------- 1. role mix from the matrix evidence ----------
    fams = json.load(open(ARGS.families, encoding="utf-8"))["families"]
    ev = [json.loads(l) for l in open(os.path.join(ARGS.run, "evidence.jsonl"), encoding="utf-8") if l.strip()]
    ev = [e for e in ev if e.get("domain") != "Personal and other" and (e.get("date") or "") >= since.date().isoformat()]
    weight = defaultdict(float)
    proof = defaultdict(list)
    for e in ev:
        text = " ".join([e["skill"], e["capability"], " ".join(e.get("platforms", []))])
        best, best_w = None, 0.0
        for name, f in fams.items():
            w = f["domains"].get(e["domain"], 0.0)
            if any(re.search(p, text, re.I) for p in f["core"]):
                w = max(w, 0.6) + 0.2
            if w > best_w:
                best, best_w = name, w
        if not best:
            continue
        pts = e["depth"] * best_w
        weight[best] += pts
        if len(proof[best]) < 5:
            proof[best].append(f"{e.get('date', '')} {e['skill']}")
    total = sum(weight.values()) or 1
    mix = sorted(({"family": k, "share": round(v / total, 3), "evidence_points": round(v, 1), "examples": proof[k]}
                  for k, v in weight.items()), key=lambda x: -x["share"])

    # ---------- 2. intensity from timestamps ----------
    stamps = []
    corpus = [json.loads(l) for l in open(os.path.join(ARGS.run, "corpus.jsonl"), encoding="utf-8")]
    seen_code = set()
    for r in corpus:
        if r.get("personal"):
            continue
        if r["source"] == "claude-code":
            sid = r["id"].split(":", 1)[1]
            folder = r.get("account", "")
            path = os.path.join(HOME, ".claude", "projects", folder, sid + ".jsonl")
            if os.path.exists(path) and path not in seen_code:
                seen_code.add(path)
                stamps += [(t, "claude-code") for t in message_times(path)]
        elif r["source"] in ("memory", "skill"):
            continue
        else:
            # chats and harvested records carry first/last only: count both ends
            for t in {r.get("first"), r.get("last")}:
                if t:
                    stamps.append((t, r["source"]))
    hours = set()
    days = set()
    by_src = Counter()
    evening = weekend = n = 0
    for t, src in stamps:
        d = parse_ts(t)
        if not d or d < since:
            continue
        n += 1
        by_src[src] += 1
        hours.add(d.strftime("%Y-%m-%d %H"))
        days.add(d.date())
        if d.weekday() >= 5:
            weekend += 1
        elif d.hour >= 18 or d.hour < 8:
            evening += 1
    weeks = defaultdict(lambda: {"hours": set(), "days": set()})
    for h in hours:
        d = datetime.strptime(h, "%Y-%m-%d %H")
        wk = d.strftime("%G-W%V")
        weeks[wk]["hours"].add(h)
        weeks[wk]["days"].add(d.date())
    wk_hours = sorted(len(v["hours"]) for v in weeks.values())
    med = wk_hours[len(wk_hours) // 2] if wk_hours else 0
    p90 = wk_hours[int(len(wk_hours) * 0.9)] if wk_hours else 0
    top_weeks = sorted(((k, len(v["hours"])) for k, v in weeks.items()), key=lambda kv: -kv[1])[:5]
    intensity = {
        "window": f"{since.date()} to {now.date()} ({ARGS.tz if tz() else 'computer local time'})",
        "timestamps_counted": n, "by_source": dict(by_src),
        "active_days": len(days), "active_weeks": len(weeks),
        "median_active_hours_per_week": med, "p90_active_hours_per_week": p90,
        "evening_share": round(evening / n, 3) if n else 0, "weekend_share": round(weekend / n, 3) if n else 0,
        "busiest_weeks": [{"week": k, "active_hours": v} for k, v in top_weeks],
        "note": "Active hours = clock hours with at least one traced action. Work with no digital trace "
                "(meetings without transcripts, calls, thinking) is missing, so real hours are higher. "
                "The person confirms real weekly hours in pay_inputs.json.",
    }

    # ---------- 3. scope signals ----------
    scope = defaultdict(list)
    for r in corpus:
        if r.get("personal") or (r.get("last") or "") < since.date().isoformat():
            continue
        for t in r.get("user_turns", []):
            txt = t.get("text", "")
            for label, pat in SCOPE.items():
                m = re.search(pat, txt, re.I)
                if m and len(scope[label]) < 8:
                    s = max(0, m.start() - 60)
                    scope[label].append({"date": (r.get("last") or "")[:10], "title": r.get("title", "")[:80],
                                         "line": re.sub(r"\s+", " ", txt[s: m.end() + 80])})
    out = {"built": now.date().isoformat(), "months": ARGS.months, "role_mix": mix, "intensity": intensity,
           "scope_signals": scope, "evidence_rows_in_window": len(ev)}
    os.makedirs(os.path.dirname(os.path.abspath(ARGS.out)), exist_ok=True)
    json.dump(out, open(ARGS.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"Role mix over the last {ARGS.months} months ({len(ev)} evidence rows):")
    for m_ in mix[:8]:
        print(f"  {m_['share'] * 100:5.1f}%  {m_['family']}")
    print(f"\nIntensity: {n} traced actions on {len(days)} days in {len(weeks)} weeks. "
          f"Median {med} active hours/week (90th percentile {p90}). "
          f"Evenings {intensity['evening_share'] * 100:.0f}%, weekends {intensity['weekend_share'] * 100:.0f}% of activity.")
    print("Scope signals found: " + ", ".join(f"{k} ({len(v)})" for k, v in scope.items()))
    print(f"\nWrote {ARGS.out}")


if __name__ == "__main__":
    main()
