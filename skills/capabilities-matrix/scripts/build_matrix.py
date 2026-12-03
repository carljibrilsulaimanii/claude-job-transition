"""
build_matrix.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the capabilities-matrix skill (scripts/build_matrix.py). Run with Python 3:
           python -I build_matrix.py --run <run folder> [--include-personal] [--title "..."]
What:    Rolls <run>/evidence.jsonl up into the capabilities matrix:
           matrix.xlsx  Matrix (one row per atomic skill), Capabilities rollup, Platform x Domain
                        heat map, Timeline by month, and every Evidence row with its link
           matrix.csv   the Matrix sheet
           matrix.md    domain > capability > skill, readable in any editor
           matrix.json  the same data for other tools
           site/index.html  a self-contained page (search, filters, evidence drill-down) ready to
                        publish as a claude.ai artifact
         Level and recency are computed from the evidence, never typed by hand (rules below).
Why:     The reading pass produces hundreds of evidence rows; leadership and hiring managers need
         one view that says what the person can do, how deeply, how recently, and the proof.

Level rules (per atomic skill):
  Expert       max depth >= 4, 4+ conversations, 2+ shipped
  Advanced     max depth >= 4, and 2+ conversations or 1+ shipped
  Proficient   max depth >= 3
  Working      max depth = 2
  Exposure     max depth = 1
Recency: Current = last evidence within 90 days of the newest evidence date, Recent = within 365,
         Past = older.
"""
import argparse, csv, html, json, os, sys
from collections import Counter, defaultdict
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
LEVELS = ["Expert", "Advanced", "Proficient", "Working", "Exposure"]
HANDS_ON = {"designed", "built", "configured", "automated", "integrated", "migrated", "debugged",
            "reconciled", "tested"}


def level_for(max_depth, n, shipped):
    if max_depth >= 4 and n >= 4 and shipped >= 2:
        return "Expert"
    if max_depth >= 4 and (n >= 2 or shipped >= 1):
        return "Advanced"
    if max_depth >= 3:
        return "Proficient"
    if max_depth == 2:
        return "Working"
    return "Exposure"


def days_between(a, b):
    try:
        return (date.fromisoformat(b) - date.fromisoformat(a)).days
    except Exception:
        return 9999


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--include-personal", action="store_true")
    ap.add_argument("--title", default="")
    args = ap.parse_args()
    cfg = json.load(open(os.path.join(SKILL, "config.json"), encoding="utf-8"))
    title = args.title or f"{cfg.get('owner_name', 'Capabilities')} capabilities matrix"
    ev = [json.loads(l) for l in open(os.path.join(args.run, "evidence.jsonl"), encoding="utf-8") if l.strip()]
    if not args.include_personal:
        ev = [e for e in ev if e["domain"] != "Personal and other"]
    if not ev:
        print("No evidence rows yet.")
        return
    newest = max(e["date"] for e in ev if e.get("date"))

    groups = defaultdict(list)
    for e in ev:
        groups[(e["domain"], e["capability"], e["skill"])].append(e)

    rows = []
    for (d, c, s), es in groups.items():
        convs = {e["conv_id"] for e in es}
        shipped = len({e["conv_id"] for e in es if e.get("outcome") == "shipped"})
        max_depth = max(e["depth"] for e in es)
        dates = sorted(e["date"] for e in es if e.get("date"))
        firsts = sorted(e.get("first_date") or e["date"] for e in es if e.get("date"))
        last = dates[-1] if dates else ""
        gap = days_between(last, newest)
        plats = Counter(p for e in es for p in e["platforms"])
        acts = Counter(e["action"] for e in es)
        roles = Counter(e.get("role", "owner") for e in es)
        srcs = Counter(e["source"] for e in es)
        hands_on = any(e["action"] in HANDS_ON and e["source"] == "claude-code" for e in es)
        examples = sorted(es, key=lambda e: (-e["depth"], e["date"]), reverse=False)[:4]
        rows.append({
            "domain": d, "capability": c, "skill": s,
            "level": level_for(max_depth, len(convs), shipped),
            "max_depth": max_depth,
            "avg_depth": round(sum(e["depth"] for e in es) / len(es), 1),
            "conversations": len(convs), "shipped": shipped,
            "first_seen": firsts[0] if firsts else "", "last_seen": last,
            "recency": "Current" if gap <= 90 else ("Recent" if gap <= 365 else "Past"),
            "hands_on": "yes" if hands_on else "no",
            "actions": ", ".join(a for a, _ in acts.most_common()),
            "roles": ", ".join(r for r, _ in roles.most_common()),
            "platforms": ", ".join(p for p, _ in plats.most_common(6)),
            "sources": ", ".join(f"{k} {v}" for k, v in srcs.most_common()),
            "artifacts": "; ".join(dict.fromkeys(e["artifact"] for e in es if e.get("artifact")).keys())[:400],
            "examples": [{"title": e["title"], "date": e["date"], "link": e["link"], "evidence": e["evidence"],
                          "depth": e["depth"], "action": e["action"], "outcome": e.get("outcome", "")} for e in examples],
        })
    rows.sort(key=lambda r: (r["domain"], r["capability"], LEVELS.index(r["level"]), -r["conversations"]))

    out = args.run
    # ---- JSON
    meta = {"title": title, "built": date.today().isoformat(), "evidence_rows": len(ev),
            "conversations": len({e["conv_id"] for e in ev}), "skills": len(rows),
            "domains": len({r["domain"] for r in rows}), "newest_evidence": newest,
            "sources": dict(Counter(e["source"] for e in ev))}
    json.dump({"meta": meta, "matrix": rows}, open(os.path.join(out, "matrix.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # ---- CSV
    cols = ["domain", "capability", "skill", "level", "max_depth", "avg_depth", "conversations", "shipped",
            "first_seen", "last_seen", "recency", "hands_on", "actions", "roles", "platforms", "sources", "artifacts"]
    with open(os.path.join(out, "matrix.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cols + ["example_1", "example_1_link"])
        for r in rows:
            ex = r["examples"][0] if r["examples"] else {}
            w.writerow([r[c] for c in cols] + [ex.get("title", ""), ex.get("link", "")])

    # ---- Markdown
    md = [f"# {title}", "", f"Built {meta['built']} from {meta['evidence_rows']} evidence rows across "
          f"{meta['conversations']} conversations. {meta['skills']} atomic skills in {meta['domains']} domains.", ""]
    for d in sorted({r["domain"] for r in rows}):
        md += [f"## {d}", ""]
        for c in sorted({r["capability"] for r in rows if r["domain"] == d}):
            md += [f"### {c}", "", "| Skill | Level | Depth | Convos | Last seen | Platforms |", "|---|---|---|---|---|---|"]
            for r in [r for r in rows if r["domain"] == d and r["capability"] == c]:
                md.append(f"| {r['skill']} | {r['level']} | {r['max_depth']} | {r['conversations']} | {r['last_seen']} | {r['platforms']} |")
            md.append("")
    open(os.path.join(out, "matrix.md"), "w", encoding="utf-8").write("\n".join(md))

    # ---- Excel
    try:
        try:
            import openpyxl  # noqa: F401
        except ImportError:
            # python -I hides the user's site-packages, where pip --user puts openpyxl
            import site
            sys.path.append(site.getusersitepackages())
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.formatting.rule import ColorScaleRule
        from openpyxl.utils import get_column_letter
        wb = Workbook()
        ws = wb.active
        ws.title = "Matrix"
        ws.append(cols + ["example", "example link"])
        for r in rows:
            ex = r["examples"][0] if r["examples"] else {}
            ws.append([r[c] for c in cols] + [ex.get("title", ""), ex.get("link", "")])
        widths = [30, 34, 60, 11, 9, 9, 13, 8, 11, 11, 9, 9, 28, 18, 30, 22, 50, 40, 40]
        for i, wdt in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = wdt
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="2F3B52")
        ws.freeze_panes = "D2"
        ws.auto_filter.ref = ws.dimensions
        fills = {"Expert": "1B5E20", "Advanced": "2E7D32", "Proficient": "66BB6A", "Working": "C5E1A5", "Exposure": "EEEEEE"}
        for row in ws.iter_rows(min_row=2, min_col=4, max_col=4):
            for cell in row:
                cell.fill = PatternFill("solid", fgColor=fills.get(cell.value, "FFFFFF"))
                if cell.value in ("Expert", "Advanced"):
                    cell.font = Font(color="FFFFFF", bold=True)
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=cell.column in (3, 13, 15, 17, 18))

        # Capabilities rollup
        cs = wb.create_sheet("Capabilities")
        cs.append(["domain", "capability", "skills", "top level", "conversations", "max depth", "last seen", "platforms"])
        roll = defaultdict(list)
        for r in rows:
            roll[(r["domain"], r["capability"])].append(r)
        for (d, c), rs in sorted(roll.items()):
            top = min((LEVELS.index(r["level"]) for r in rs))
            cs.append([d, c, len(rs), LEVELS[top], len({x["link"] for r in rs for x in r["examples"]}),
                       max(r["max_depth"] for r in rs), max(r["last_seen"] for r in rs),
                       ", ".join(p for p, _ in Counter(p.strip() for r in rs for p in r["platforms"].split(",") if p.strip()).most_common(6))])
        for cell in cs[1]:
            cell.font = Font(bold=True)
        cs.freeze_panes = "C2"
        cs.auto_filter.ref = cs.dimensions
        for i, wdt in enumerate([32, 40, 8, 12, 13, 10, 11, 50], 1):
            cs.column_dimensions[get_column_letter(i)].width = wdt

        # Platform x Domain heat map (distinct conversations)
        hs = wb.create_sheet("Platforms x Domains")
        doms = sorted({e["domain"] for e in ev})
        plat_c = Counter(p for e in ev for p in e["platforms"])
        plats = [p for p, _ in plat_c.most_common(40)]
        hs.append(["platform"] + doms + ["total"])
        cell_convs = defaultdict(set)
        for e in ev:
            for p in e["platforms"]:
                cell_convs[(p, e["domain"])].add(e["conv_id"])
        for p in plats:
            vals = [len(cell_convs[(p, d)]) for d in doms]
            hs.append([p] + vals + [sum(vals)])
        for cell in hs[1]:
            cell.font = Font(bold=True)
            cell.alignment = Alignment(text_rotation=60)
        hs.column_dimensions["A"].width = 26
        if plats:
            rng = f"B2:{get_column_letter(len(doms) + 1)}{len(plats) + 1}"
            hs.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF",
                                                              end_type="max", end_color="2E7D32"))
        hs.freeze_panes = "B2"

        # Timeline: distinct skills evidenced per domain per month
        ts = wb.create_sheet("Timeline")
        months = sorted({e["date"][:7] for e in ev if e.get("date")})
        ts.append(["domain"] + months)
        tl = defaultdict(set)
        for e in ev:
            tl[(e["domain"], e["date"][:7])].add(e["skill"])
        for d in doms:
            ts.append([d] + [len(tl[(d, m)]) for m in months])
        for cell in ts[1]:
            cell.font = Font(bold=True)
        ts.column_dimensions["A"].width = 40
        if months:
            ts.conditional_formatting.add(f"B2:{get_column_letter(len(months) + 1)}{len(doms) + 1}",
                                          ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF",
                                                         end_type="max", end_color="1565C0"))

        # Evidence
        es_ = wb.create_sheet("Evidence")
        ecols = ["date", "domain", "capability", "skill", "action", "depth", "role", "outcome", "platforms",
                 "artifact", "evidence", "source", "account", "title", "link", "conv_id"]
        es_.append(ecols)
        for e in sorted(ev, key=lambda e: e.get("date", ""), reverse=True):
            es_.append([", ".join(e[c]) if c == "platforms" else e.get(c, "") for c in ecols])
        for cell in es_[1]:
            cell.font = Font(bold=True)
        es_.freeze_panes = "E2"
        es_.auto_filter.ref = es_.dimensions
        wb.save(os.path.join(out, "matrix.xlsx"))
    except ImportError:
        print("openpyxl not installed: skipped matrix.xlsx (pip install openpyxl)")

    # ---- Job-search handoff: capabilities ranked for the job-search skill's "search by capability"
    # step. The script fills the evidence; the model fills search_phrases and titles (SKILL.md step 5).
    hand_path = os.path.join(out, "job_search_handoff.json")
    prior = {}
    if os.path.exists(hand_path):
        for c in json.load(open(hand_path, encoding="utf-8")).get("capabilities", []):
            prior[(c["domain"], c["capability"])] = c
    caps = defaultdict(list)
    for r in rows:
        caps[(r["domain"], r["capability"])].append(r)
    hand = []
    for (d, c), rs in caps.items():
        top = min(LEVELS.index(r["level"]) for r in rs)
        if top > LEVELS.index("Proficient"):
            continue  # Working / Exposure only: not a search lane
        best = sorted(rs, key=lambda r: (LEVELS.index(r["level"]), -r["conversations"]))
        old = prior.get((d, c), {})
        hand.append({
            "domain": d, "capability": c, "level": LEVELS[top],
            "skills": len(rs), "conversations": sum(r["conversations"] for r in rs),
            "last_seen": max(r["last_seen"] for r in rs),
            "recency": "Current" if any(r["recency"] == "Current" for r in rs) else
                       ("Recent" if any(r["recency"] == "Recent" for r in rs) else "Past"),
            "hands_on": any(r["hands_on"] == "yes" for r in rs),
            "platforms": [p for p, _ in Counter(p.strip() for r in rs for p in r["platforms"].split(",") if p.strip()).most_common(8)],
            "top_skills": [r["skill"] for r in best[:6]],
            "proof": [f"{x['date']} {x['title']}: {x['evidence']}" for r in best[:3] for x in r["examples"][:1]],
            "search_phrases": old.get("search_phrases", []),
            "titles": old.get("titles", []),
            "resume_bullets": old.get("resume_bullets", []),
        })
    hand.sort(key=lambda h: (LEVELS.index(h["level"]), {"Current": 0, "Recent": 1, "Past": 2}[h["recency"]], -h["conversations"]))
    json.dump({"about": "Capabilities ranked for job search (section 2 of the job-search skill: search by capability, "
                        "not title). search_phrases = 2-3 word outcome/activity terms; titles = 4-8 job titles the "
                        "same work hides under; resume_bullets = proof lines with numbers. Filled by the model; "
                        "kept across rebuilds.",
               "owner": cfg.get("owner_name", ""), "built": meta["built"], "capabilities": hand},
              open(hand_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # ---- HTML page
    site = os.path.join(out, "site")
    os.makedirs(site, exist_ok=True)
    tpl = open(os.path.join(SKILL, "references", "page_template.html"), encoding="utf-8").read()
    data = json.dumps({"meta": meta, "matrix": rows}, ensure_ascii=False).replace("</", "<\\/")
    page = tpl.replace("__TITLE__", html.escape(title)).replace("__DATA__", data)
    open(os.path.join(site, "index.html"), "w", encoding="utf-8").write(page)

    lv = Counter(r["level"] for r in rows)
    print(f"{len(rows)} atomic skills in {meta['domains']} domains from {len(ev)} evidence rows "
          f"({meta['conversations']} conversations).")
    print("Levels: " + ", ".join(f"{k} {lv.get(k, 0)}" for k in LEVELS))
    unfilled = sum(1 for h in hand if not h["titles"])
    print(f"Wrote matrix.xlsx, matrix.csv, matrix.md, matrix.json, job_search_handoff.json and site/index.html in {out}")
    print(f"Job-search handoff: {len(hand)} capabilities at Proficient or above; {unfilled} still need search_phrases/titles.")


if __name__ == "__main__":
    main()
