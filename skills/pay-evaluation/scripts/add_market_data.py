"""
add_market_data.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the pay-evaluation skill (scripts/add_market_data.py). Run with Python 3:
           python -I add_market_data.py --out <pay folder>/market.json --file points.json
           python -I add_market_data.py --out <pay folder>/market.json --summary
What:    The only way market pay data enters a pay evaluation. Each data point is one sourced
         number for one role: a salary survey page (Glassdoor, Salary.com, Built In, Levels.fyi,
         BLS OES), a posting's published range (Indeed, LinkedIn, a company careers page), a
         recruiter's or interviewer's stated range, or an offer. The gate checks the fields,
         normalizes hourly and monthly figures to annual, drops repeats (same family, source and
         url), refuses points older than --max-age-days unless marked, and appends.
         --summary prints, per role family, how many points of each kind and the median of the
         midpoints, so gaps (a family with one source) show before the calculation runs.
Why:     A pay range is only as good as its inputs. One gate keeps every number sourced, dated
         and comparable (annual base vs total), so the range can be defended line by line.

Point fields:
  family   role family name (must match role_families.json, or "other: <title>")
  title    the job title the number is for
  level    junior | mid | senior | lead | director | head | unknown
  location city/metro, "remote US" or "national"
  kind     survey | posting | recruiter | interview | offer | gov
  pay_type base | total | ote          (ote = base + target commission/bonus)
  low, mid, high  numbers (any may be null, but mid or both low and high are required)
  period   year | hour | month         (default year; hour x 2080, month x 12)
  source   publisher or company        url   link to the page or posting
  date     YYYY-MM-DD the figure was read or published      note  optional
"""
import argparse, json, os, sys
from datetime import date

KINDS = {"survey", "posting", "recruiter", "interview", "offer", "gov"}
TYPES = {"base", "total", "ote"}
LEVELS = {"junior", "mid", "senior", "lead", "director", "head", "unknown"}
MULT = {"year": 1, "hour": 2080, "month": 12}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--file")
    ap.add_argument("--families", default=os.path.join(os.path.expanduser("~"), ".claude", "skills",
                                                       "job-transition", "references", "role_families.json"))
    ap.add_argument("--max-age-days", type=int, default=365)
    ap.add_argument("--summary", action="store_true")
    args = ap.parse_args()
    have = json.load(open(args.out, encoding="utf-8")) if os.path.exists(args.out) else {"points": []}
    if args.summary:
        by = {}
        for p in have["points"]:
            by.setdefault(p["family"], []).append(p)
        for fam, ps in sorted(by.items()):
            kinds = {}
            for p in ps:
                kinds[p["kind"]] = kinds.get(p["kind"], 0) + 1
            mids = sorted(p["mid_annual"] for p in ps if p.get("pay_type") == "base")
            med = mids[len(mids) // 2] if mids else None
            print(f"{fam}: {len(ps)} points ({', '.join(f'{k} {v}' for k, v in kinds.items())})"
                  + (f"; median base midpoint ${med:,.0f}" if med else "; no base figures"))
        return
    fams = set(json.load(open(args.families, encoding="utf-8"))["families"]) if os.path.exists(args.families) else set()
    pts = json.load(open(args.file, encoding="utf-8")) if args.file and args.file != "-" else json.load(sys.stdin)
    if isinstance(pts, dict):
        pts = [pts]
    keys = {(p["family"], p["source"], p.get("url", ""), p.get("title", "")) for p in have["points"]}
    errors, added = [], []
    today = date.today()
    for i, p in enumerate(pts):
        miss = [k for k in ("family", "title", "location", "kind", "pay_type", "source", "date") if not p.get(k)]
        if miss:
            errors.append(f"point {i}: missing {miss}")
            continue
        if fams and p["family"] not in fams and not p["family"].startswith("other:"):
            errors.append(f"point {i}: family '{p['family']}' not in role_families.json (or use 'other: <title>')")
            continue
        if p["kind"] not in KINDS or p["pay_type"] not in TYPES:
            errors.append(f"point {i}: kind must be {sorted(KINDS)}, pay_type {sorted(TYPES)}")
            continue
        p.setdefault("level", "unknown")
        if p["level"] not in LEVELS:
            errors.append(f"point {i}: level must be one of {sorted(LEVELS)}")
            continue
        if p["kind"] not in ("recruiter", "interview", "offer") and not p.get("url"):
            errors.append(f"point {i}: a {p['kind']} point needs the url it came from")
            continue
        m = MULT.get(p.get("period", "year"))
        if not m:
            errors.append(f"point {i}: period must be year, hour or month")
            continue
        try:
            lo, mid, hi = (float(p[k]) * m if p.get(k) not in (None, "") else None for k in ("low", "mid", "high"))
        except Exception:
            errors.append(f"point {i}: low/mid/high must be numbers")
            continue
        if mid is None and (lo is None or hi is None):
            errors.append(f"point {i}: needs mid, or both low and high")
            continue
        if lo and hi and lo > hi:
            errors.append(f"point {i}: low is above high")
            continue
        try:
            age = (today - date.fromisoformat(p["date"])).days
        except Exception:
            errors.append(f"point {i}: date must be YYYY-MM-DD")
            continue
        if age > args.max_age_days and not p.get("note", "").lower().startswith("old ok"):
            errors.append(f"point {i}: {age} days old; use a fresher figure or start the note with 'old ok:'")
            continue
        p["low_annual"], p["high_annual"] = lo, hi
        p["mid_annual"] = mid if mid is not None else (lo + hi) / 2
        k = (p["family"], p["source"], p.get("url", ""), p.get("title", ""))
        if k in keys:
            continue
        keys.add(k)
        added.append(p)
    if errors:
        print("NOT SAVED. Fix these and resend the whole file:\n" + "\n".join(errors))
        sys.exit(1)
    have["points"].extend(added)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    json.dump(have, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Added {len(added)} points ({len(pts) - len(added)} repeats). {len(have['points'])} in {args.out}")


if __name__ == "__main__":
    main()
