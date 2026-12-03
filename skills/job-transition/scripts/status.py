"""
status.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/status.py). Run with Python 3:
           python -I status.py                         show every phase and what's next
           python -I status.py --set 3 done --note "4 guides pushed"
What:    Keeps <workspace>/status.json: the eleven phases (0-10), each todo / in_progress / done /
         skipped, with a dated note. "Where am I?" and resuming in a new session start here.
Why:     A job transition runs for weeks across many sessions. The next session must know what
         is finished without rereading everything.
"""
import argparse, json, os, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
PHASES = ["0 Setup and compliance", "1 Harvest the evidence", "2 Capabilities matrix",
          "3 Pay evaluation", "4 Repo ideas list", "5 Sanitized guides to GitHub", "6 Pick three target roles",
          "7 Master and three tailored resumes", "8 Portfolio site", "9 Job search with the three resumes",
          "10 Keep it current"]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", nargs=2, metavar=("PHASE", "STATE"))
    ap.add_argument("--note", default="")
    args = ap.parse_args()
    cfg = json.load(open(os.path.join(SKILL, "config.json"), encoding="utf-8"))
    ws = os.path.expanduser(cfg["workspace"])
    os.makedirs(ws, exist_ok=True)
    path = os.path.join(ws, "status.json")
    st = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else \
        {"phases": [{"phase": p, "state": "todo", "notes": []} for p in PHASES]}
    if args.set:
        i, state = int(args.set[0]), args.set[1]
        if state not in ("todo", "in_progress", "done", "skipped"):
            sys.exit("state must be todo, in_progress, done or skipped")
        st["phases"][i]["state"] = state
        if args.note:
            st["phases"][i]["notes"].append(f"{date.today().isoformat()}: {args.note}")
        json.dump(st, open(path, "w", encoding="utf-8"), indent=1)
    for p in st["phases"]:
        mark = {"done": "[x]", "in_progress": "[~]", "skipped": "[-]"}.get(p["state"], "[ ]")
        print(f"{mark} {p['phase']}" + (f"  - {p['notes'][-1]}" if p["notes"] else ""))
    nxt = next((p["phase"] for p in st["phases"] if p["state"] in ("todo", "in_progress")), None)
    print(f"\nNext: {nxt}" if nxt else "\nAll phases done or skipped.")


if __name__ == "__main__":
    main()
