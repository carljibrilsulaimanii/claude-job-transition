"""
ideas_page.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/ideas_page.py). Run with Python 3:
           python -I ideas_page.py [--doc <repo ideas doc .md>] [--out <WS>/reports/repo-ideas]
                    [--candidates <scratch>/guide-candidates.md]
What:    Phase 4's findings page. Renders the repo ideas doc (the github-guide-repo repo ideas list's output:
         ranked candidates, designed but never built, not repo material, cross-checks, fold-ins,
         already created) into one self-contained page to publish as a private claude.ai artifact:
         summary tiles (how many ranked candidates, by status), a jump bar to every section, and
         every table and list from the doc. --candidates adds the chat-history scan's table
         (find-guide-candidates.py --out) as its own section.
Why:     The person picks which rows become guides. A page with the candidates up top and every
         row readable on a phone is easier to choose from than a 60 KB Markdown file.

The doc is internal (it names the employer and its systems): the page stays private.
"""
import argparse, html, json, os, re, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r"\1", s)  # local links: keep the text
    s = re.sub(r"(?<![\"'>=])(https?://[^\s<)]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', s)
    return s


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:60]


def md_to_html(md):
    out, toc, i = [], [], 0
    lines = md.splitlines()
    in_list = False
    para = []

    def flush_para():
        nonlocal para
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para = []

    while i < len(lines):
        l = lines[i]
        if l.strip().startswith("<!--"):
            while i < len(lines) and "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", l)
        if m:
            flush_para()
            if in_list:
                out.append("</ul>"); in_list = False
            lvl, text = len(m.group(1)), m.group(2).strip()
            sid = slug(text)
            if lvl <= 3:
                toc.append((lvl, text, sid))
            out.append(f'<h{min(lvl + 1, 4)} id="{sid}">{inline(text)}</h{min(lvl + 1, 4)}>')
            i += 1
            continue
        if l.startswith("|") and i + 1 < len(lines) and re.match(r"^\|\s*:?-{2,}", lines[i + 1]):
            flush_para()
            head = [c.strip() for c in l.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            t = ['<div class="scroll"><table><tr>' + "".join(f"<th>{inline(h)}</th>" for h in head) + "</tr>"]
            for r in rows:
                cells = []
                for k, c in enumerate(r):
                    cls = ""
                    if head and k < len(head) and head[k].lower().startswith("status"):
                        low = c.lower()
                        cls = ' class="st ' + ("ok" if re.search(r"built|ran|live|ready|running", low) and "not" not in low[:12] else
                                               "warn" if re.search(r"not confirmed|partial|design|unknown|idea", low) else "") + '"'
                    cells.append(f"<td{cls}>{inline(c)}</td>")
                t.append("<tr>" + "".join(cells) + "</tr>")
            t.append("</table></div>")
            out.append("".join(t))
            continue
        lm = re.match(r"^\s*[-*]\s+(.*)$", l)
        if lm:
            flush_para()
            if not in_list:
                out.append("<ul>"); in_list = True
            out.append(f"<li>{inline(lm.group(1))}</li>")
            i += 1
            continue
        if not l.strip():
            flush_para()
            if in_list:
                out.append("</ul>"); in_list = False
            i += 1
            continue
        para.append(l.strip())
        i += 1
    flush_para()
    if in_list:
        out.append("</ul>")
    return "\n".join(out), toc


def count_rows(md, heading_pat):
    m = re.search(rf"^#+\s*{heading_pat}.*?$(.*?)(?=^#\s|^##\s|\Z)", md, re.S | re.M | re.I)
    if not m:
        return 0, []
    rows = [l for l in m.group(1).splitlines() if l.startswith("|") and not re.match(r"^\|\s*:?-{2,}", l)]
    return max(0, len(rows) - 1), rows[1:]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    cfg = json.load(open(os.path.join(SKILL, "config.json"), encoding="utf-8"))
    ws = os.path.expanduser(cfg["workspace"])
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default=os.path.expanduser(cfg.get("github", {}).get("ideas_doc", "")))
    ap.add_argument("--out", default=os.path.join(ws, "reports", "repo-ideas"))
    ap.add_argument("--candidates", default="")
    args = ap.parse_args()
    md = open(args.doc, encoding="utf-8").read()
    n_ranked, ranked_rows = count_rows(md, r"Ranked candidates")
    n_designed, _ = count_rows(md, r"Designed but never built")
    n_created, _ = count_rows(md, r"Already created")
    sec = re.search(r"^##\s*Already created.*?$(.*?)(?=^##\s|\Z)", md, re.S | re.M)
    if sec:
        # one repo per distinct GitHub repo URL in the section (rows can be updated, not repeated)
        n_created = len(set(re.findall(r"https://github\.com/[\w.-]+/[\w.-]+", sec.group(1)))) or n_created
    status_counts = {}
    for r in ranked_rows:
        cells = [c.strip() for c in r.strip().strip("|").split("|")]
        st = cells[6] if len(cells) > 6 else ""
        key = "built" if re.search(r"\bbuilt\b|ran|live|running", st, re.I) else "other"
        status_counts[key] = status_counts.get(key, 0) + 1
    body, toc = md_to_html(md)
    if args.candidates and os.path.exists(args.candidates):
        cb, ctoc = md_to_html("## Chat-history scan (find-guide-candidates.py)\n\n" + open(args.candidates, encoding="utf-8").read())
        body += "\n" + cb
        toc += ctoc[:1]
    title_m = re.search(r"^#\s+(.+)$", md, re.M)
    tiles = [(n_ranked, "ranked candidates"), (status_counts.get("built", 0), "of them built and ran"),
             (n_designed, "designed, never built"), (n_created, "already published")]
    nav = "".join(f'<a href="#{sid}">{html.escape(t)}</a>' for lvl, t, sid in toc if lvl == 2)
    tpl = open(os.path.join(SKILL, "references", "doc_page_template.html"), encoding="utf-8").read()
    page = (tpl.replace("__TITLE__", "Repo Ideas")
            .replace("__SUB__", html.escape(f"From {os.path.basename(args.doc)}, rendered {date.today().isoformat()}. "
                                             f"{title_m.group(1) if title_m else ''}"))
            .replace("__TILES__", "".join(f'<div class="tile"><b>{n}</b><span>{html.escape(l)}</span></div>' for n, l in tiles))
            .replace("__NAV__", nav).replace("__BODY__", body)
            .replace("__FOOT__", "Pick the rows to build in phase 5. Internal: names the employer's systems, so keep it private."))
    os.makedirs(args.out, exist_ok=True)
    open(os.path.join(args.out, "index.html"), "w", encoding="utf-8").write(page)
    print(f"{n_ranked} ranked candidates ({status_counts.get('built', 0)} built and ran), {n_designed} designed only, "
          f"{n_created} already created. Wrote {os.path.join(args.out, 'index.html')}")


if __name__ == "__main__":
    main()
