"""
add_source_records.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/add_source_records.py). Run with Python 3:
           python -I add_source_records.py --out <workspace>/sources --source slack --file records.json
           python -I add_source_records.py --out <workspace>/sources --summary
What:    The gate for records Claude gathers through connectors (Slack, Microsoft Teams, Gmail or
         Outlook sent mail, Google or Outlook calendar). Validates each record against the
         capabilities-matrix extra-source format, strips obvious secrets and contact details from
         the text, drops repeats by id, and appends to <out>/<source>.jsonl. --summary prints the
         record count and date range per source file.
Why:     Connector results arrive a page at a time over many calls. One gate keeps the format
         right, keeps secrets and customer contact details out of the corpus, and lets a gather
         stop and resume without duplicates.
"""
import argparse, glob, json, os, re, sys

SOURCES = {"slack", "teams", "email", "calendar", "transcript", "chatgpt", "docs", "notes"}
SECRET = [re.compile(p) for p in [
    r"sk_(live|test)_[A-Za-z0-9]{8,}", r"rk_(live|test)_[A-Za-z0-9]{8,}", r"pat-[a-z0-9]{2,4}-[a-f0-9\-]{20,}",
    r"gh[pousr]_[A-Za-z0-9]{20,}", r"xox[abpr]-[A-Za-z0-9\-]{10,}", r"AKIA[0-9A-Z]{16}", r"AIza[0-9A-Za-z\-_]{30,}",
    r"eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}", r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*\S{8,}"]]
EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.\-]?)?\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4}(?!\d)")


def scrub(text, keep_domains):
    for p in SECRET:
        text = p.sub("[secret removed]", text)
    text = EMAIL.sub(lambda m: m.group(0) if m.group(0).split("@")[-1].lower() in keep_domains else "[email]", text)
    return PHONE.sub("[phone]", text)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--source")
    ap.add_argument("--file", help="JSON array of records (or - for stdin)")
    ap.add_argument("--keep-email-domain", action="append", default=[],
                    help="email domains to leave visible (e.g. the person's own company domain)")
    ap.add_argument("--summary", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if args.summary:
        for f in sorted(glob.glob(os.path.join(args.out, "*.jsonl"))):
            rows = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
            dates = sorted((r.get("first") or "")[:10] for r in rows if r.get("first"))
            print(f"{os.path.basename(f)}: {len(rows)} records" + (f", {dates[0]} to {dates[-1]}" if dates else ""))
        return
    if args.source not in SOURCES:
        sys.exit(f"--source must be one of {sorted(SOURCES)}")
    raw = sys.stdin.read() if args.file in (None, "-") else open(args.file, encoding="utf-8").read()
    recs = json.loads(raw)
    if isinstance(recs, dict):
        recs = [recs]
    path = os.path.join(args.out, f"{args.source}.jsonl")
    have = set()
    if os.path.exists(path):
        have = {json.loads(l)["id"] for l in open(path, encoding="utf-8") if l.strip()}
    keep = {d.lower() for d in args.keep_email_domain}
    errors, added, repeats = [], [], 0
    for i, r in enumerate(recs):
        if not r.get("id") or not r.get("title") or not isinstance(r.get("user_turns"), list) or not r["user_turns"]:
            errors.append(f"record {i}: needs id, title and a non-empty user_turns list")
            continue
        r["source"] = args.source
        if not str(r["id"]).startswith(args.source + ":"):
            r["id"] = f"{args.source}:{r['id']}"
        if r["id"] in have:
            repeats += 1
            continue
        turns = []
        for t in r["user_turns"]:
            if isinstance(t, str):
                t = {"kind": "typed", "text": t}
            if isinstance(t, dict) and str(t.get("text", "")).strip():
                turns.append({"kind": t.get("kind", "typed"), "text": scrub(str(t["text"]), keep)[:4000]})
        if not turns:
            errors.append(f"record {i}: no text in user_turns")
            continue
        r["user_turns"] = turns
        r["title"] = scrub(str(r["title"]), keep)[:200]
        have.add(r["id"])
        added.append(r)
    if errors:
        print("NOT SAVED. Fix these and resend the whole file:\n" + "\n".join(errors))
        sys.exit(1)
    with open(path, "a", encoding="utf-8") as f:
        for r in added:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{args.source}: added {len(added)}, skipped {repeats} repeats; {len(have)} records in {path}")


if __name__ == "__main__":
    main()
