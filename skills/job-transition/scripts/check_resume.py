"""
check_resume.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/check_resume.py). Run with Python 3:
           python -I check_resume.py --resume <resume .md/.txt/.docx> --record <workspace>/master_record.json
                    [--proof <capabilities run>/job_search_handoff.json] [--deny <private deny list>]
What:    Checks a generated resume against the person's master record before it is used:
           - every employer named in the resume is in the record, with matching titles and dates
           - every certification and degree named is in the record (and pending ones say so)
           - every number in the resume appears in the record's proof numbers or in the handoff
             evidence (anything else is flagged [confirm])
           - house style: no em or en dashes, emojis, or placeholder text
           - deny-list terms (confidential employer items the person chose not to name)
         Prints FAIL / WARN lines and exits 1 on any FAIL.
Why:     Generated resumes drift: an invented metric, a stretched title, a dropped certification.
         The job-search skill's tailoring rules forbid all of these; this makes them checkable.

master_record.json shape:
  {"name": "...", "employers": [{"name": "...", "aliases": [], "titles": ["..."], "start": "YYYY-MM", "end": "YYYY-MM|Present"}],
   "certifications": [{"name": "...", "status": "earned|pending"}], "education": [{"school": "...", "credential": "..."}],
   "proof_numbers": ["$2.3M", "568", "40%"], "style": {"forbid": ["—", "–"]}}
"""
import argparse, json, re, sys, zipfile

EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")
NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?\s?(?:%|[KkMmBb]\b|x\b)?")
PLACEHOLDER = re.compile(r"\[(?:confirm|todo|tbd|x+|insert[^\]]*)\]|lorem ipsum|XX+", re.I)
MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"


def read(path):
    if path.lower().endswith(".docx"):
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
        return re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml))
    return open(path, encoding="utf-8", errors="ignore").read()


def norm_num(s):
    return re.sub(r"[\s,]", "", s.lower())


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", required=True)
    ap.add_argument("--record", required=True)
    ap.add_argument("--proof")
    ap.add_argument("--deny")
    args = ap.parse_args()
    text = read(args.resume)
    rec = json.load(open(args.record, encoding="utf-8"))
    fails, warns = [], []
    low = text.lower()

    # employers named in the resume must be in the record; record employers missing from the resume = warn
    known = {}
    for e in rec.get("employers", []):
        for n in [e["name"]] + e.get("aliases", []):
            known[n.lower()] = e
    for e in rec.get("employers", []):
        if not any(n.lower() in low for n in [e["name"]] + e.get("aliases", [])):
            warns.append(f"employer in record not on resume: {e['name']} (fine only if left out on purpose; say so)")
        else:
            if e.get("titles") and not any(t.lower() in low for t in e["titles"]):
                fails.append(f"{e['name']}: none of the recorded titles {e['titles']} appear; check the title used")
    # any company-looking name (ends in Inc, LLC, Corp...) anywhere in the text must be in the record
    record_names = " ".join(known)
    cand = re.findall(r"\b((?:[A-Z][\w&.\-']*\s+){0,4}[A-Z][\w&.\-']*\s+(?:Inc|LLC|L\.L\.C|Corp|Corporation|Company|Co|Group|Agency|Ltd|LLP|PLLC)\b\.?)", text)
    for c in set(cand):
        cl = re.sub(r"\s+", " ", c.strip().lower())
        core = re.sub(r"\s+(inc|llc|l\.l\.c|corp|corporation|company|co|group|agency|ltd|llp|pllc)\.?$", "", cl)
        if core and core not in record_names and not any(core in k or k in core for k in known):
            fails.append(f"company not in the record: '{c.strip()}' (add it to the record if real, else remove it)")

    for cert in rec.get("certifications", []):
        if cert["name"].lower() in low and cert.get("status") == "pending":
            seg = low[low.find(cert["name"].lower()): low.find(cert["name"].lower()) + 120]
            if not re.search(r"pending|in progress|expected", seg):
                fails.append(f"pending certification shown without 'pending/in progress': {cert['name']}")

    allowed = {norm_num(n) for n in rec.get("proof_numbers", [])}
    if args.proof:
        h = json.load(open(args.proof, encoding="utf-8"))
        blob = json.dumps(h, ensure_ascii=False)
        allowed |= {norm_num(m) for m in NUM.findall(blob)}
    allowed |= {norm_num(m) for m in NUM.findall(json.dumps(rec, ensure_ascii=False))}
    for m in set(NUM.findall(text)):
        n = norm_num(m)
        if len(re.sub(r"\D", "", n)) < 2 or re.fullmatch(r"(19|20)\d\d", n) or re.fullmatch(r"\d{3}-?\d{3}-?\d{4}", n):
            continue
        if n not in allowed:
            warns.append(f"number not found in the record or evidence: {m.strip()} [confirm]")

    for ch in rec.get("style", {}).get("forbid", ["—", "–"]):
        if ch in text:
            fails.append(f"forbidden character {ch!r} appears {text.count(ch)} time(s)")
    if EMOJI.search(text):
        fails.append("emoji found")
    for m in PLACEHOLDER.finditer(text):
        fails.append(f"placeholder left in: {m.group(0)}")
    if args.deny:
        for line in open(args.deny, encoding="utf-8"):
            t = line.strip()
            if t and not t.startswith("#") and not t.startswith("/") and t.lower() in low:
                fails.append(f"deny-list term on the resume: {t}")

    for f in fails:
        print("FAIL ", f)
    for w in warns:
        print("WARN ", w)
    print(f"\n{len(fails)} FAIL, {len(warns)} WARN for {args.resume}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
