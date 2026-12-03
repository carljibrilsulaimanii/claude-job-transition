"""
harvest_report.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/harvest_report.py). Run with Python 3:
           python -I harvest_report.py [--sources <WS>/sources] [--out <WS>/reports/harvest]
What:    Phase 1's findings page. Reads every WS/sources/*.jsonl record the importers and the
         connector gate wrote and builds a self-contained page (index.html) to publish as a
         private claude.ai artifact:
           - totals and date range per source, how many records hold the person's own words
           - records per month by source (stacked bars, hover details, table view)
           - the biggest threads, chats and meetings per source (titles, dates, size)
           - platforms and tools the harvested work mentions (the capabilities-matrix patterns)
           - what the gate scrubbed (secrets, emails, phone numbers) and gaps to fix
             (enabled sources with nothing, empty months, unlabelled transcripts)
         Also writes summary.json beside it.
Why:     The person approves the harvest before the matrix reads it. A page shows at a glance
         whether each source came in, over the right window, and what it holds.

Shows titles and counts only, never message text. Chat and meeting titles can still be
sensitive: the page is published private and shared only if the person chooses.
"""
import argparse, glob, html, json, os, re, sys
from collections import Counter, defaultdict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
# fixed source -> categorical slot (color follows the source, never its rank)
SLOT = {"chatgpt": 1, "transcript": 2, "slack": 3, "teams": 4, "email": 5, "calendar": 6}
LABEL = {"chatgpt": "ChatGPT", "transcript": "Transcripts", "slack": "Slack", "teams": "Teams",
         "email": "Sent email", "calendar": "Calendar"}


def e(s):
    return html.escape(str(s if s is not None else ""))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    cfg = json.load(open(os.path.join(SKILL, "config.json"), encoding="utf-8"))
    ws = os.path.expanduser(cfg["workspace"])
    ap = argparse.ArgumentParser()
    ap.add_argument("--sources", default=os.path.join(ws, "sources"))
    ap.add_argument("--out", default=os.path.join(ws, "reports", "harvest"))
    args = ap.parse_args()
    cm_cfg_path = os.path.join(HOME, ".claude", "skills", "capabilities-matrix", "config.json")
    platforms = json.load(open(cm_cfg_path, encoding="utf-8"))["platforms"] if os.path.exists(cm_cfg_path) else {}

    recs = defaultdict(list)
    for f in sorted(glob.glob(os.path.join(args.sources, "*.jsonl"))):
        src = os.path.splitext(os.path.basename(f))[0]
        for line in open(f, encoding="utf-8", errors="ignore"):
            if line.strip():
                try:
                    recs[src].append(json.loads(line))
                except Exception:
                    pass
    if not recs:
        sys.exit(f"No *.jsonl in {args.sources}. Run the phase 1 importers first.")

    summary, months, top, scrub, plat = {}, defaultdict(Counter), {}, Counter(), Counter()
    for src, rs in recs.items():
        dates = sorted((r.get("first") or r.get("last") or "")[:10] for r in rs if (r.get("first") or r.get("last")))
        own = sum(1 for r in rs if any(t.get("kind") not in ("unlabelled",) for t in r.get("user_turns", [])))
        unl = sum(1 for r in rs if r.get("user_turns") and all(t.get("kind") == "unlabelled" for t in r["user_turns"]))
        chars = sum(sum(len(t.get("text", "")) for t in r.get("user_turns", [])) for r in rs)
        summary[src] = {"records": len(rs), "first": dates[0] if dates else "", "last": dates[-1] if dates else "",
                        "with_own_words": own, "unlabelled": unl, "chars": chars}
        for r in rs:
            m = (r.get("first") or r.get("last") or "")[:7]
            if m:
                months[m][src] += 1
            txt = " ".join(t.get("text", "") for t in r.get("user_turns", []))
            scrub["secrets"] += txt.count("[secret removed]")
            scrub["emails"] += txt.count("[email]")
            scrub["phones"] += txt.count("[phone]")
            low = (txt + " " + (r.get("title") or "")).lower()
            for name, pats in platforms.items():
                if any(re.search(p, low) for p in pats):
                    plat[name] += 1
        top[src] = sorted(rs, key=lambda r: -sum(len(t.get("text", "")) for t in r.get("user_turns", [])))[:10]

    # gaps
    gaps = []
    for name, conf in (cfg.get("sources") or {}).items():
        if isinstance(conf, dict) and conf.get("enabled") and name not in recs and name != "granola":
            gaps.append(f"{name.title()} is enabled in config but nothing was harvested yet.")
    if cfg.get("sources", {}).get("chatgpt_exports") and "chatgpt" not in recs:
        gaps.append("A ChatGPT export is configured but chatgpt.jsonl is missing: run import_chatgpt.py.")
    allm = sorted(months)
    if allm:
        y, mo = map(int, allm[0].split("-"))
        ly, lm = map(int, allm[-1].split("-"))
        while (y, mo) <= (ly, lm):
            k = f"{y:04d}-{mo:02d}"
            if k not in months:
                gaps.append(f"No records at all in {k}.")
            mo += 1
            if mo > 12:
                y, mo = y + 1, 1
    t = summary.get("transcript")
    if t and t["unlabelled"] > t["records"] / 2:
        gaps.append(f"{t['unlabelled']} of {t['records']} transcripts have no speaker labels matching you; "
                    "the matrix reader will have to judge who spoke. Check --owner labels.")

    total = sum(s["records"] for s in summary.values())
    srcs = sorted(recs, key=lambda s: SLOT.get(s, 9))
    data = {"built": date.today().isoformat(), "summary": summary, "months": {m: dict(c) for m, c in sorted(months.items())},
            "sources": srcs, "labels": {s: LABEL.get(s, s.title()) for s in srcs}, "slots": {s: SLOT.get(s, 7) for s in srcs},
            "platforms": plat.most_common(20), "scrub": dict(scrub), "gaps": gaps, "total": total,
            "top": {s: [{"title": r.get("title", "")[:140], "date": (r.get("last") or r.get("first") or "")[:10],
                         "turns": len(r.get("user_turns", [])), "link": r.get("link", "") if str(r.get("link", "")).startswith("http") else ""}
                        for r in top[s]] for s in srcs}}
    os.makedirs(args.out, exist_ok=True)
    json.dump(data, open(os.path.join(args.out, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tpl = open(os.path.join(SKILL, "references", "harvest_template.html"), encoding="utf-8").read()
    page = tpl.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    open(os.path.join(args.out, "index.html"), "w", encoding="utf-8").write(page)
    print(f"{total} records from {len(srcs)} sources: " + ", ".join(f"{LABEL.get(s, s)} {summary[s]['records']}" for s in srcs))
    for g in gaps[:8]:
        print("GAP:", g)
    print(f"Wrote {os.path.join(args.out, 'index.html')} (publish it as a private artifact: SKILL.md phase 1).")


if __name__ == "__main__":
    main()
