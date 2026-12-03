"""
pick_roles.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/pick_roles.py). Run with Python 3:
           python -I pick_roles.py --matrix <capabilities run>/matrix.json --out <workspace>/roles_candidates.json
                    [--families <skill>/references/role_families.json] [--top 8]
What:    Scores every role family in role_families.json against the person's capabilities matrix
         and ranks them. For each family: a fit score (level x recency x hands-on, over the skills
         that fall in the family's domains or match its core signals), coverage (share of the
         family's core signals the person shows at Proficient or above), the strongest proving
         skills, the gaps (core signals with no Proficient evidence), titles and search phrases.
         Writes the ranked list for the model to check against the job market and the person's
         wishes before three are chosen (SKILL.md phase 6).
Why:     "What should I be applying for?" is answered from evidence, not from the last job title.
         The script does the counting; the person and the market make the call.
"""
import argparse, json, os, re, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
LEVEL_W = {"Expert": 5.0, "Advanced": 4.0, "Proficient": 3.0, "Working": 1.5, "Exposure": 0.5}
RECENCY_W = {"Current": 1.0, "Recent": 0.8, "Past": 0.5}


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--matrix", required=True)
    ap.add_argument("--families", default=os.path.join(SKILL, "references", "role_families.json"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--top", type=int, default=8)
    args = ap.parse_args()
    rows = json.load(open(args.matrix, encoding="utf-8"))["matrix"]
    fams = json.load(open(args.families, encoding="utf-8"))["families"]
    results = []
    for name, f in fams.items():
        core = [re.compile(p, re.I) for p in f["core"]]
        score, hits = 0.0, []
        core_hit = defaultdict(list)
        for r in rows:
            text = " ".join([r["skill"], r["capability"], r.get("platforms", ""), r.get("artifacts", "")])
            dom_w = f["domains"].get(r["domain"], 0.0)
            sig = [i for i, p in enumerate(core) if p.search(text)]
            if not dom_w and not sig:
                continue
            w = max(dom_w, 0.6 if sig else 0.0)
            pts = LEVEL_W[r["level"]] * RECENCY_W.get(r["recency"], 0.5) * (1.2 if r.get("hands_on") == "yes" else 1.0) * w
            score += pts
            hits.append((pts, r))
            if LEVEL_W[r["level"]] >= LEVEL_W["Proficient"]:
                for i in sig:
                    core_hit[i].append(r["skill"])
        coverage = len(core_hit) / len(core) if core else 0
        hits.sort(key=lambda h: -h[0])
        results.append({
            "family": name, "score": round(score, 1), "coverage": round(coverage, 2),
            "fit": round(score * (0.5 + coverage), 1),
            "skills_counted": len(hits),
            "proof": [{"skill": r["skill"], "level": r["level"], "last_seen": r["last_seen"],
                       "example": (r["examples"][0]["title"] if r.get("examples") else "")} for _, r in hits[:8]],
            "gaps": [f["core"][i] for i in range(len(core)) if i not in core_hit],
            "titles": f["titles"], "search_phrases": f["search_phrases"], "adjacent": f.get("adjacent", []),
        })
    results.sort(key=lambda r: -r["fit"])
    top = results[: args.top]
    json.dump({"about": "Ranked role families from the capabilities matrix. fit = score x (0.5 + coverage). "
                        "Check the top candidates against live postings (count and pay, local and remote) "
                        "and the person's wishes before choosing three for roles.json.",
               "candidates": top}, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{'Family':40} {'fit':>7} {'score':>7} {'cover':>6} {'skills':>6}")
    for r in top:
        print(f"{r['family']:40} {r['fit']:7} {r['score']:7} {r['coverage']:6} {r['skills_counted']:6}")
        if r["gaps"]:
            print(f"   gaps: {', '.join(r['gaps'][:4])}")
    print(f"\nWrote {args.out}")


if __name__ == "__main__":
    main()
