"""
build_portfolio.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET) (v2.0: layout of jibrilsulaiman.com)
Deploy:  Part of the job-transition skill (scripts/build_portfolio.py). Run with Python 3:
           python -I build_portfolio.py --init --workspace <ws> --matrix <run>/matrix.json --roles <ws>/roles.json
                    [--repos <ws>/portfolio/repos.json] [--record <ws>/master_record.json]
           python -I build_portfolio.py --content <ws>/portfolio/portfolio.json --out <ws>/portfolio/site
What:    --init drafts portfolio.json from the evidence, in the layout of the reference site
         (references/portfolio_template.html): utility links, nav with a CTA pill, hero, stats strip,
         About (quote + technical foundation groups), numbered case studies (one per employer in the
         master record, newest first, with Impact / Challenge / Solution / The Process / Headline
         Result / Platforms), the three target roles, the public GitHub guide repos, capability
         chips from the matrix (Expert/Advanced), certifications from the master record, contact.
         repos.json = `gh repo list <user> --visibility=public --json name,description,url,repositoryTopics,updatedAt --limit 200`.
         The model fills the copy with the person; every claim must trace to evidence.
         Without --init it renders portfolio.json into <out>/index.html plus .nojekyll. Empty
         sections are left out. The folder deploys as-is to GitHub Pages, Netlify or Cloudflare
         Pages, or publishes as a claude.ai artifact.
Why:     Hiring managers want proof. The case studies, guides and capabilities are that proof,
         tied to the three roles the resumes target, in a layout the person already uses.
"""
import argparse, html, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
LEVELS = ["Expert", "Advanced", "Proficient", "Working", "Exposure"]
CASE_SUBS = ["Impact", "Challenge", "Solution", "The Process", "Headline Result", "My Team", "Platforms"]


def e(s):
    return html.escape(str(s or ""))


def link(item, cls=""):
    return f'<a{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} href="{e(item.get("href") or item.get("url"))}" rel="noopener">{e(item.get("label"))}</a>'


def stats_html(stats):
    if not stats:
        return ""
    return '<div class="stats">' + "".join(f'<div class="stat"><b>{e(s.get("value"))}</b><span>{e(s.get("label"))}</span></div>'
                                           for s in stats) + "</div>"


def sub_html(s):
    body = s.get("bullets")
    if isinstance(body, list) and body:
        inner = "<ul>" + "".join(f"<li>{e(b)}</li>" for b in body) + "</ul>"
    elif s.get("chips"):
        inner = '<div class="chips small">' + "".join(f"<span>{e(c)}</span>" for c in s["chips"]) + "</div>"
    elif s.get("text"):
        inner = f"<p>{e(s['text'])}</p>"
    else:
        return ""
    return f'<div class="sub"><h4>{e(s.get("heading"))}</h4>{inner}</div>'


def section(sid, data, inner):
    if not inner:
        return ""
    head = (f'<p class="eyebrow">{e(data.get("eyebrow"))}</p>' if data.get("eyebrow") else "") + \
           (f'<h2>{e(data.get("heading"))}</h2>' if data.get("heading") else "") + \
           (f'<p class="intro">{e(data.get("intro"))}</p>' if data.get("intro") else "")
    return f'<section id="{sid}"><div class="wrap">{head}{inner}</div></section>\n'


def render(args):
    c = json.load(open(args.content, encoding="utf-8"))
    tpl = open(os.path.join(SKILL, "references", "portfolio_template.html"), encoding="utf-8").read()
    util = c.get("utility_links") or []
    util_html = ('<div class="util"><div class="wrap">' + "".join(link(u) for u in util) + "</div></div>") if util else ""
    sec_ids = [("about", "About"), ("work", "Work"), ("roles", "Roles"), ("guides", "Guides"),
               ("capabilities", "Capabilities"), ("certs", "Certifications"), ("contact", "Contact")]
    present = []

    h = c.get("hero", {})
    hero_left = (f'<p class="eyebrow">{e(h.get("eyebrow"))}</p>' if h.get("eyebrow") else "") + \
        "<h1>" + "".join(f"<span>{e(l)}</span>" for l in (h.get("title_lines") or [c.get("name", "")])) + "</h1>" + \
        (f'<p class="lead">{e(h.get("lead"))}</p>' if h.get("lead") else "") + \
        (f'<p class="body">{e(h.get("body"))}</p>' if h.get("body") else "") + \
        '<div class="btns">' + "".join(link(b, f"btn {k}") for k, b in (("primary", h.get("primary")), ("secondary", h.get("secondary"))) if b) + "</div>"
    hero_right = (f'<figure class="portrait"><img src="{e(h["photo"])}" alt="{e(c.get("name"))}">'
                  f'<figcaption>{e(h.get("location"))}</figcaption></figure>') if h.get("photo") else \
                 (f'<p class="body">{e(h.get("location"))}</p>' if h.get("location") else "")
    hero = f'<div class="grid2"><div>{hero_left}</div><div>{hero_right}</div></div>{stats_html(c.get("stats"))}'

    sections = []
    a = c.get("about", {})
    about_inner = (f'<p class="quote">{e(a.get("quote"))}</p>' if a.get("quote") else "") + \
                  (f'<p class="sig">{e(a.get("signature"))}</p>' if a.get("signature") else "")
    for grp in ("blocks", "foundation"):
        items = a.get(grp) or []
        if items:
            if grp == "foundation" and a.get("foundation_heading"):
                about_inner += f'<h3 style="margin:26px 0 12px">{e(a["foundation_heading"])}</h3>'
            about_inner += '<div class="cols">' + "".join(f'<div class="card"><h3>{e(b.get("heading"))}</h3><p>{e(b.get("text"))}</p></div>' for b in items) + "</div>"
    sections.append(("about", section("about", a, about_inner)))

    w = c.get("work", {})
    cases = ""
    for i, cs in enumerate(w.get("cases") or [], 1):
        gallery = "".join(f'<figure><img src="{e(g["src"])}" alt="{e(g.get("caption"))}"><figcaption>{e(g.get("caption"))}</figcaption></figure>'
                          for g in cs.get("images") or [] if g.get("src"))
        links_ = " · ".join(link(l) for l in cs.get("links") or [])
        cases += (f'<article class="case"><div class="case-head"><span class="num">{i:02d}</span><h3>{e(cs.get("company"))}</h3>'
                  + (f'<span class="badge">{e(cs["status"])}</span>' if cs.get("status") else "") + "</div>"
                  + (f'<p class="meta">{e(cs.get("meta"))}</p>' if cs.get("meta") else "")
                  + (f'<p class="role">{e(cs.get("role"))}</p>' if cs.get("role") else "")
                  + (f'<p class="headline">{e(cs.get("headline"))}</p>' if cs.get("headline") else "")
                  + (f'<p>{e(cs.get("description"))}</p>' if cs.get("description") else "")
                  + stats_html(cs.get("stats"))
                  + (f'<div class="gallery">{gallery}</div>' if gallery else "")
                  + "".join(sub_html(s) for s in cs.get("sections") or [])
                  + (f'<p class="meta" style="margin-top:14px">{links_}</p>' if links_ else "")
                  + "</article>")
    sections.append(("work", section("work", w, cases)))

    r = c.get("roles", {})
    roles = "".join(f'<div class="card"><span class="tag">{e(x.get("tag"))}</span><h3>{e(x.get("title"))}</h3><p>{e(x.get("pitch"))}</p>'
                    + ('<div class="chips small" style="margin-top:8px">' + "".join(f"<span>{e(s)}</span>" for s in x.get("capabilities", [])) + "</div>" if x.get("capabilities") else "")
                    + "</div>" for x in r.get("items") or [])
    sections.append(("roles", section("roles", r, f'<div class="cols">{roles}</div>' if roles else "")))

    g = c.get("guides", {})
    feats = [x for x in g.get("items") or [] if x.get("featured", True)]
    guides = "".join(f'<div class="card"><h3><a href="{e(x.get("url"))}" rel="noopener">{e(x.get("name"))}</a></h3><p>{e(x.get("summary"))}</p>'
                     + (f'<p style="margin-top:6px;color:var(--ink)"><b>{e(x["result"])}</b></p>' if x.get("result") else "")
                     + ('<div class="chips small" style="margin-top:8px">' + "".join(f"<span>{e(s)}</span>" for s in x.get("stack", [])) + "</div>" if x.get("stack") else "")
                     + "</div>" for x in feats)
    sections.append(("guides", section("guides", g, f'<div class="cols">{guides}</div>' if guides else "")))

    cp = c.get("capabilities", {})
    chips = "".join(f"<span>{e(x)}</span>" for x in cp.get("chips") or [])
    sections.append(("capabilities", section("capabilities", cp, f'<div class="chips">{chips}</div>' if chips else "")))

    ce = c.get("certs", {})
    certs = "".join(f'<div class="cert">' + (f'<img src="{e(x["image"])}" alt="">' if x.get("image") else "")
                    + f'<b>{e(x.get("name"))}</b><span>{e(" · ".join(v for v in (x.get("issuer"), x.get("detail")) if v))}</span></div>'
                    for x in ce.get("items") or [])
    sections.append(("certs", section("certs", ce, f'<div class="certs">{certs}</div>' if certs else "")))

    ct = c.get("contact", {})
    ct_inner = (f'<p class="intro">{e(ct.get("text"))}</p>' if ct.get("text") else "") + \
               (f'<div class="btns" style="justify-content:center">{link(ct["cta"], "btn primary")}</div>' if ct.get("cta") else "")
    contact = section("contact", {k: ct.get(k) for k in ("eyebrow", "heading")}, ct_inner).replace('<section id="contact">', '<section id="contact" class="contact">')
    sections.append(("contact", contact))

    body = ""
    for sid, htm in sections:
        if htm:
            body += htm
            present.append(sid)
    labels = dict(sec_ids)
    nav = "".join(f'<a href="#{s}">{labels[s]}</a>' for s in present if s in labels and s != "roles")
    if c.get("nav_cta"):
        nav += link(c["nav_cta"], "pill")
    page = (tpl.replace("__TITLE__", e(c.get("name"))).replace("__DESCRIPTION__", e((c.get("hero") or {}).get("lead") or c.get("name")))
            .replace("__UTIL__", util_html).replace("__BRAND__", e(c.get("brand") or c.get("name")))
            .replace("__NAV__", nav).replace("__HERO__", hero).replace("__SECTIONS__", body)
            .replace("__FOOTER__", e(c.get("footer") or c.get("name"))))
    os.makedirs(args.out, exist_ok=True)
    open(os.path.join(args.out, "index.html"), "w", encoding="utf-8").write(page)
    open(os.path.join(args.out, ".nojekyll"), "w").close()
    todo = [p for p in walk_todo(c)]
    print(f"Rendered {os.path.join(args.out, 'index.html')}: sections {', '.join(present)}.")
    if todo:
        print(f"{len(todo)} fields still say TODO, e.g.: " + "; ".join(todo[:6]))


def walk_todo(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_todo(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_todo(v, f"{path}[{i}]")
    elif isinstance(obj, str) and obj.startswith("TODO"):
        yield path


def init(args):
    matrix = json.load(open(args.matrix, encoding="utf-8"))["matrix"]
    roles = json.load(open(args.roles, encoding="utf-8")).get("roles", [])
    cfg = json.load(open(os.path.join(SKILL, "config.json"), encoding="utf-8"))
    person = cfg.get("person", {})
    rec = json.load(open(args.record, encoding="utf-8")) if args.record and os.path.exists(args.record) else {}
    repos = json.load(open(args.repos, encoding="utf-8")) if args.repos and os.path.exists(args.repos) else []
    ghu = cfg.get("github", {}).get("user", "")
    top = sorted([r for r in matrix if r["level"] in ("Expert", "Advanced")],
                 key=lambda r: (LEVELS.index(r["level"]), -r["conversations"]))
    chips, seen = [], set()
    for r in top:
        if r["capability"] not in seen:
            seen.add(r["capability"])
            chips.append(r["capability"])
    plats = {}
    for r in top:
        for p in r["platforms"].split(","):
            p = p.strip()
            if p:
                plats[p] = plats.get(p, 0) + 1
    emps = sorted(rec.get("employers", []), key=lambda x: x.get("start", ""), reverse=True)
    content = {
        "name": person.get("name", "TODO name"),
        "brand": "/ " + person.get("name", ""),
        "utility_links": [{"label": "LinkedIn", "url": person.get("linkedin", "TODO")},
                          {"label": "GitHub", "url": f"https://github.com/{ghu}" if ghu else "TODO"}],
        "nav_cta": {"label": "TODO short availability line (e.g. Open to RevOps roles)", "href": "#contact"},
        "hero": {"eyebrow": " · ".join(r.get("family", r["target_title"]) for r in roles[:3]) or "TODO eyebrow",
                 "title_lines": ["TODO headline line 1", "TODO line 2", "TODO line 3"],
                 "lead": "TODO one bold line: what you build and for whom", "body": "TODO two sentences, proof-led",
                 "primary": {"label": "See the work →", "href": "#work"},
                 "secondary": {"label": "Let's talk", "href": "#contact"},
                 "photo": person.get("photo_url", ""), "location": person.get("home_metro", "")},
        "stats": [{"value": "TODO", "label": "TODO stat from the evidence (source company in parentheses)"} for _ in range(4)],
        "about": {"quote": "TODO first-person paragraph", "signature": person.get("name", ""),
                  "blocks": [{"heading": "Track record", "text": "TODO"}],
                  "foundation_heading": "Technical Foundation",
                  "foundation": [{"heading": d, "text": "TODO one paragraph from the matrix"} for d in
                                 list(dict.fromkeys(r["domain"] for r in top))[:4]]},
        "work": {"eyebrow": "Selected work", "heading": "TODO section headline", "intro": "TODO one line",
                 "cases": [{"company": x["name"], "meta": "TODO industry · location · badge",
                            "role": (x.get("titles") or ["TODO"])[0],
                            "status": "Current" if str(x.get("end", "")).lower() == "present" else "",
                            "headline": "TODO one-line result", "description": "TODO",
                            "stats": [{"value": "TODO", "label": "TODO"}],
                            "sections": [{"heading": h, "bullets": ["TODO"]} if h in ("Impact", "The Process") else
                                         {"heading": h, "chips": ["TODO"]} if h == "Platforms" else
                                         {"heading": h, "text": "TODO"} for h in CASE_SUBS if h != "My Team"],
                            "images": [], "links": []} for x in emps] or [],
        },
        "roles": {"eyebrow": "What I'm looking for", "heading": "Three roles I'm built for",
                  "items": [{"tag": r["tag"], "title": r["target_title"], "pitch": r.get("pitch", "TODO one line"),
                             "capabilities": r.get("capabilities", [])[:6]} for r in roles]},
        "guides": {"eyebrow": "Open-source guides", "heading": "Systems I built, written up so anyone can rebuild them",
                   "items": [{"name": p["name"].replace("-", " ").title(), "url": p["url"], "summary": p.get("description") or "",
                              "stack": [t["name"] if isinstance(t, dict) else t for t in (p.get("repositoryTopics") or [])][:6],
                              "result": "", "featured": True} for p in repos]},
        "capabilities": {"eyebrow": "What I run", "heading": "TODO capabilities headline", "chips": chips[:24]},
        "certs": {"eyebrow": "Credentials", "heading": "TODO certifications headline",
                  "items": [{"name": x["name"], "issuer": x.get("issuer", ""),
                             "detail": "In progress" if x.get("status") == "pending" else str(x.get("year", "")),
                             "image": x.get("badge_url", "")} for x in rec.get("certifications", [])]},
        "contact": {"eyebrow": "Let's work together", "heading": "TODO closing question",
                    "text": "TODO one paragraph", "cta": {"label": "Start a conversation →", "url": person.get("booking_url", "TODO")}},
        "footer": f"{person.get('name', '')} · TODO tagline",
        "_platforms_seen": dict(sorted(plats.items(), key=lambda kv: -kv[1])[:30]),
    }
    os.makedirs(os.path.dirname(args.content), exist_ok=True)
    json.dump(content, open(args.content, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"Drafted {args.content}: {len(content['work']['cases'])} case studies, {len(content['roles']['items'])} roles, "
          f"{len(content['guides']['items'])} guides, {len(content['capabilities']['chips'])} capability chips, "
          f"{len(content['certs']['items'])} certifications. Fill every TODO, then render.")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--workspace")
    ap.add_argument("--matrix")
    ap.add_argument("--roles")
    ap.add_argument("--repos")
    ap.add_argument("--record")
    ap.add_argument("--content")
    ap.add_argument("--out")
    args = ap.parse_args()
    if args.init:
        if not (args.workspace and args.matrix and args.roles):
            sys.exit("--init needs --workspace, --matrix and --roles")
        args.content = args.content or os.path.join(args.workspace, "portfolio", "portfolio.json")
        init(args)
    else:
        if not (args.content and args.out):
            sys.exit("render needs --content and --out")
        render(args)


if __name__ == "__main__":
    main()
