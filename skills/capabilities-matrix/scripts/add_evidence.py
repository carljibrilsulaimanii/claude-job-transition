"""
add_evidence.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the capabilities-matrix skill (scripts/add_evidence.py). Run with Python 3:
           python -I add_evidence.py --run <run folder> --file rows.json [--batch batch_007.md]
           python -I add_evidence.py --run <run folder> --vocab [--domain "Paid media"]
           python -I add_evidence.py --run <run folder> --status
What:    The only way evidence enters the matrix. Validates each extracted capability row against the
         schema in references/extraction.md, checks the conversation id exists in the corpus, stamps
         the conversation's date, source and link, drops exact repeats, warns about near-duplicate
         skill names (so the reader reuses one name), and appends to <run>/evidence.jsonl.
         With --batch it also marks that batch done in batches/index.json.
         --vocab prints the skill names used so far (domain > capability > skill) to reuse.
         --status prints batches done and to do.
Why:     Many reading passes over hundreds of conversations drift: names multiply ("HubSpot workflow
         custom code" vs "Custom code actions in HubSpot workflows"). One gate keeps the vocabulary
         and the fields consistent so the matrix rolls up cleanly.
"""
import argparse, difflib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)

ACTIONS = ["designed", "built", "configured", "automated", "integrated", "migrated", "debugged",
           "analyzed", "reconciled", "reported", "documented", "wrote", "trained", "advised",
           "managed", "researched", "tested", "reviewed", "negotiated", "presented"]
OUTCOMES = ["shipped", "in_progress", "handed_off", "abandoned", "advice_only", "unknown"]
ROLES = ["owner", "co-builder", "directed", "reviewer", "learner"]
# platforms may be empty: copywriting, strategy or hiring work often names no system
REQUIRED = ["conv_id", "domain", "capability", "skill", "action", "depth", "evidence"]


def load_corpus_index(run):
    idx = {}
    for line in open(os.path.join(run, "corpus.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        idx[r["id"]] = r
    return idx


def load_domains():
    path = os.path.join(SKILL, "references", "domains.json")
    return json.load(open(path, encoding="utf-8"))["domains"]


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def existing(run):
    path = os.path.join(run, "evidence.jsonl")
    if not os.path.exists(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def vocab(rows, domain=None):
    tree = {}
    for r in rows:
        if domain and r["domain"] != domain:
            continue
        tree.setdefault(r["domain"], {}).setdefault(r["capability"], {}).setdefault(r["skill"], 0)
        tree[r["domain"]][r["capability"]][r["skill"]] += 1
    out = []
    for d in sorted(tree):
        out.append(f"## {d}")
        for c in sorted(tree[d]):
            out.append(f"  - {c}")
            for s, n in sorted(tree[d][c].items(), key=lambda kv: -kv[1]):
                out.append(f"      * {s}  [{n}]")
    return "\n".join(out) if out else "(no evidence yet)"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--file", help="JSON file holding a list of rows (or - for stdin)")
    ap.add_argument("--batch", help="batch file name to mark done after a clean add")
    ap.add_argument("--vocab", action="store_true")
    ap.add_argument("--domain")
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()

    have = existing(args.run)
    if args.vocab:
        print(vocab(have, args.domain))
        return
    idx_path = os.path.join(args.run, "batches", "index.json")
    if args.status:
        index = json.load(open(idx_path, encoding="utf-8"))
        done = [b["file"] for b in index["batches"] if b["status"] == "done"]
        todo = [b["file"] for b in index["batches"] if b["status"] == "todo"]
        print(f"done {len(done)}, to do {len(todo)}; evidence rows {len(have)}")
        print("next:", todo[0] if todo else "none")
        return

    raw = sys.stdin.read() if args.file in (None, "-") else open(args.file, encoding="utf-8").read()
    rows = json.loads(raw)
    if isinstance(rows, dict):
        rows = [rows]
    corpus = load_corpus_index(args.run)
    domains = load_domains()
    known_skills = {norm(r["skill"]): r["skill"] for r in have}
    seen = {(r["conv_id"], norm(r["skill"])) for r in have}
    errors, warnings, added = [], [], []
    for i, r in enumerate(rows):
        miss = [k for k in REQUIRED if r.get(k) in (None, "", [])]
        if miss:
            errors.append(f"row {i}: missing {miss}")
            continue
        if r["conv_id"] not in corpus:
            errors.append(f"row {i}: conv_id {r['conv_id']} not in corpus")
            continue
        if r["domain"] not in domains:
            errors.append(f"row {i}: domain '{r['domain']}' not in references/domains.json")
            continue
        if r["action"] not in ACTIONS:
            errors.append(f"row {i}: action '{r['action']}' not one of {ACTIONS}")
            continue
        r.setdefault("outcome", "unknown")
        r.setdefault("role", "owner")
        if r["outcome"] not in OUTCOMES:
            errors.append(f"row {i}: outcome '{r['outcome']}' not one of {OUTCOMES}")
            continue
        if r["role"] not in ROLES:
            errors.append(f"row {i}: role '{r['role']}' not one of {ROLES}")
            continue
        try:
            r["depth"] = int(r["depth"])
            assert 1 <= r["depth"] <= 5
        except Exception:
            errors.append(f"row {i}: depth must be 1-5")
            continue
        r.setdefault("platforms", [])
        if not isinstance(r["platforms"], list):
            r["platforms"] = [p.strip() for p in str(r["platforms"]).split(",") if p.strip()]
        if len(r["skill"].split()) < 4:
            warnings.append(f"row {i}: skill '{r['skill']}' is short; atomic skills read as verb + object + platform/context")
        key = (r["conv_id"], norm(r["skill"]))
        if key in seen:
            continue
        n = norm(r["skill"])
        if n not in known_skills:
            close = difflib.get_close_matches(n, list(known_skills), n=1, cutoff=0.86)
            if close:
                warnings.append(f"row {i}: '{r['skill']}' is close to existing '{known_skills[close[0]]}'; reuse it if it means the same thing")
        c = corpus[r["conv_id"]]
        r["date"] = (c.get("last") or c.get("first") or "")[:10]
        r["first_date"] = (c.get("first") or "")[:10]
        r["source"] = c["source"]
        r["account"] = c["account"]
        r["title"] = c["title"]
        r["link"] = c["link"]
        r["evidence"] = r["evidence"][:300]
        seen.add(key)
        known_skills.setdefault(n, r["skill"])
        added.append(r)
    if errors:
        print("NOT SAVED. Fix these rows and resend the whole file:")
        print("\n".join(errors))
        if warnings:
            print("\nWarnings:\n" + "\n".join(warnings))
        sys.exit(1)
    with open(os.path.join(args.run, "evidence.jsonl"), "a", encoding="utf-8") as f:
        for r in added:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Added {len(added)} rows ({len(rows) - len(added)} repeats skipped). Total {len(have) + len(added)}.")
    if warnings:
        print("Warnings (saved anyway; fix names in a follow-up if needed):\n" + "\n".join(warnings))
    if args.batch:
        index = json.load(open(idx_path, encoding="utf-8"))
        for b in index["batches"]:
            if b["file"] == args.batch:
                b["status"] = "done"
        json.dump(index, open(idx_path, "w", encoding="utf-8"), indent=1)
        print(f"Marked {args.batch} done.")


if __name__ == "__main__":
    main()
