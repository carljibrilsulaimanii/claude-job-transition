"""
collect.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the capabilities-matrix skill (scripts/collect.py). Run with Python 3:
           python -I collect.py --out <run folder> [--scope all|work] [--since YYYY-MM-DD]
What:    Builds one corpus of every conversation the user has had with Claude:
           - every Claude Code session transcript under ~/.claude/projects (all record types:
             typed messages, messages sent mid-turn, artifact comments, Claude's replies, tool calls)
           - every claude.ai chat in each claude.ai connector cache (cache.sqlite, filled by the
             connector's sync_chats tool), one bridge per claude.ai login
           - memory files and installed skills, as supporting evidence of what was built
         and writes <out>/corpus.jsonl (one record per conversation) plus <out>/collect_report.md.
Why:     A capabilities matrix is only as good as its coverage. Reading conversations one by one
         through MCP tools misses most of them and floods the context; reading the local stores
         directly sees all of them and keeps only the signals the reading pass needs.

The script never reads cookies or the bridges' .env files. It reads only cache.sqlite, which the
connector's sync_chats tool fills.
"""
import argparse, glob, json, os, re, sqlite3, sys
from collections import Counter
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
PROJECTS = os.path.join(HOME, ".claude", "projects")

AGENT_MARKERS = ("[Subagent hand-back]", "Another Claude session sent a message",
                 "<agent-message", "<task-notification", "<side-sessions-event")
SYSTEM_PREFIXES = ("Base directory for this skill", "<system-reminder>", "<command-name>",
                   "<local-command", "Caveat:", "<artifact-view-context")
CONTINUED = "This session is being continued from a previous conversation"
URL_RE = re.compile(r"https?://([a-zA-Z0-9.-]+\.[a-z]{2,})")


MCP_NAMES = {}


def load_config():
    with open(os.path.join(SKILL, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    MCP_NAMES.update(cfg.get("mcp_names", {}))
    return cfg


def clean(txt, limit):
    txt = re.sub(r"<system-reminder>.*?</system-reminder>", " ", txt, flags=re.S)
    # claude.ai bodies inline tool calls and results; they are noise for capability reading
    txt = re.sub(r"\[tool_use [^\]]*\]", "[tool]", txt)
    txt = re.sub(r"\[tool_result:[^\]]*\]", "", txt)
    txt = re.sub(r"\[attachment ([^\]]*)\]", r"[file \1]", txt)
    txt = re.sub(r"<pasted_content[^>]*>", "[pasted] ", txt)
    txt = re.sub(r"</pasted_content[^>]*>", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt[:limit] + (" ..." if len(txt) > limit else "")


def platform_hits(text, platforms):
    hits = {}
    low = text.lower()
    for name, pats in platforms.items():
        n = sum(len(re.findall(p, low)) for p in pats)
        if n:
            hits[name] = n
    return hits


def personal_flag(text, pats):
    low = text.lower()
    return sum(1 for p in pats if re.search(p, low))


# ---------- Claude Code sessions ----------

def user_kind(txt, base):
    head = txt[:600]
    if any(m in head for m in AGENT_MARKERS):
        return None
    if txt.lstrip().startswith(SYSTEM_PREFIXES):
        return None
    if txt.startswith("[Artifact comment"):
        return "artifact comment"
    return base


def read_code_session(path):
    rec_out = {"user": [], "claude_last": "", "tools": Counter(), "mcp": Counter(),
               "skills": Counter(), "files": Counter(), "commands": Counter(),
               "domains": Counter(), "title": None, "first": None, "last": None,
               "continued": False, "chars": 0}
    for line in open(path, encoding="utf-8", errors="ignore"):
        try:
            rec = json.loads(line)
        except Exception:
            continue
        t = rec.get("type")
        ts = rec.get("timestamp")
        if ts:
            rec_out["first"] = rec_out["first"] or ts
            rec_out["last"] = ts
        if t == "custom-title":
            rec_out["title"] = rec.get("customTitle") or rec_out["title"]
            continue
        if t == "summary" and not rec_out["title"]:
            rec_out["title"] = rec.get("summary")
            continue
        texts = []
        if t == "queue-operation":
            c = rec.get("content")
            if isinstance(c, str):
                texts.append(("user", c, "sent mid-turn"))
        elif t == "attachment":
            p = (rec.get("attachment") or {}).get("prompt")
            if isinstance(p, str):
                texts.append(("user", p, "sent mid-turn"))
        elif t in ("user", "assistant"):
            if rec.get("isSidechain"):
                continue
            content = (rec.get("message") or {}).get("content")
            if isinstance(content, str):
                texts.append(("user" if t == "user" else "claude", content, "typed"))
            else:
                for part in content or []:
                    if not isinstance(part, dict):
                        continue
                    pt = part.get("type")
                    if pt == "text":
                        texts.append(("user" if t == "user" else "claude", part.get("text", ""), "typed"))
                    elif pt == "tool_use" and t == "assistant":
                        name = part.get("name", "")
                        inp = part.get("input") or {}
                        if name.startswith("mcp__"):
                            bits = name.split("__")
                            server = MCP_NAMES.get(bits[1], bits[1])
                            rec_out["mcp"][server] += 1
                            name = f"{server}.{bits[-1]}"
                        rec_out["tools"][name] += 1
                        if name == "Skill" and inp.get("skill"):
                            rec_out["skills"][inp["skill"]] += 1
                        fp = inp.get("file_path") or inp.get("notebook_path")
                        if name in ("Write", "Edit", "NotebookEdit") and fp:
                            rec_out["files"][fp.replace("\\", "/")] += 1
                        cmd = inp.get("command")
                        if name in ("Bash", "PowerShell") and isinstance(cmd, str):
                            body = re.sub(r"^\s*cd\s+(\"[^\"]*\"|\S+)\s*(&&|;)\s*", "", cmd)
                            first = [w for w in re.split(r"[\s;&|]+", body.strip()) if w][0:2]
                            rec_out["commands"][" ".join(first)[:40]] += 1
        for who, txt, how in texts:
            if not isinstance(txt, str) or not txt.strip():
                continue
            rec_out["chars"] += len(txt)
            if who == "user":
                if txt.startswith(CONTINUED):
                    rec_out["continued"] = True
                    continue
                kind = user_kind(txt, how)
                if kind is None:
                    continue
                for d in URL_RE.findall(txt):
                    rec_out["domains"][d.lower()] += 1
                rec_out["user"].append((kind, txt))
            else:
                rec_out["claude_last"] = txt
    return rec_out


def collect_code(cfg, since, out_rows):
    files = sorted(glob.glob(os.path.join(PROJECTS, "*", "*.jsonl")))
    for f in files:
        folder = os.path.basename(os.path.dirname(f))
        sid = os.path.basename(f)[:-6]
        r = read_code_session(f)
        if not r["user"]:
            continue
        if since and (r["last"] or "") < since:
            continue
        all_user = "\n".join(t for _, t in r["user"])
        out_rows.append({
            "id": f"code:{sid}",
            "source": "claude-code",
            "account": folder,
            "title": r["title"] or clean(r["user"][0][1], 80),
            "first": (r["first"] or "")[:19], "last": (r["last"] or "")[:19],
            "continued": r["continued"],
            "n_user_turns": len(r["user"]),
            "user_turns": [{"kind": k, "text": clean(t, cfg["turn_chars"])} for k, t in r["user"]],
            "claude_last": clean(r["claude_last"], cfg["claude_chars"]),
            "tools": dict(r["tools"].most_common(25)),
            "mcp_servers": dict(r["mcp"]),
            "skills_used": dict(r["skills"]),
            "files_written": [p for p, _ in r["files"].most_common(30)],
            "commands": dict(r["commands"].most_common(15)),
            "domains": dict(r["domains"].most_common(15)),
            "platforms": platform_hits(all_user + " " + " ".join(r["files"]) + " " + " ".join(r["mcp"]), cfg["platforms"]),
            "personal_score": personal_flag(all_user[:20000], cfg["personal_patterns"]),
            "link": f"session {sid} in {folder}",
            "chars": r["chars"],
        })


# ---------- claude.ai chats (connector caches) ----------

TURN_RE = re.compile(r"(?:^|\n\n)(USER|CLAUDE): ")


def split_body(body):
    parts = TURN_RE.split(body or "")
    turns = []
    i = 1
    while i < len(parts) - 1:
        turns.append((parts[i], parts[i + 1]))
        i += 2
    return turns


def collect_claude_ai(cfg, since, out_rows, report):
    for b in cfg["claude_ai_bridges"]:
        path = os.path.expandvars(os.path.expanduser(b["cache"]))
        if not os.path.exists(path):
            report.append(f"- claude.ai `{b['server']}`: cache not found at {path} (run its sync_chats first)")
            continue
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        rows = con.execute("SELECT uuid, name, created_at, updated_at, project, body FROM chats").fetchall()
        n = 0
        for uuid, name, created, updated, project, body in rows:
            if since and (updated or "") < since:
                continue
            turns = split_body(body)
            user = [t for w, t in turns if w == "USER" and t.strip()]
            # claude.ai stores each retry as a branch; drop exact repeats of the same ask
            seen, uniq = set(), []
            for u in user:
                k = u.strip()[:300]
                if k not in seen:
                    seen.add(k)
                    uniq.append(u)
            claude = [t for w, t in turns if w == "CLAUDE" and t.strip()]
            tools = Counter(re.findall(r"\[tool_use ([\w:.\-]+)", body or ""))
            all_user = "\n".join(uniq)
            out_rows.append({
                "id": f"chat:{uuid}",
                "source": "claude.ai",
                "account": b["label"],
                "title": name or clean(uniq[0] if uniq else "", 80),
                "first": (created or "")[:19], "last": (updated or "")[:19],
                "continued": False,
                "n_user_turns": len(uniq),
                "user_turns": [{"kind": "typed", "text": clean(u, cfg["turn_chars"])} for u in uniq],
                "claude_last": clean(claude[-1] if claude else "", cfg["claude_chars"]),
                "tools": dict(tools.most_common(25)),
                "mcp_servers": {}, "skills_used": {}, "files_written": [], "commands": {},
                "domains": dict(Counter(d.lower() for d in URL_RE.findall(all_user)).most_common(15)),
                "platforms": platform_hits(all_user + " " + (name or ""), cfg["platforms"]),
                "personal_score": personal_flag(all_user[:20000] + " " + (name or ""), cfg["personal_patterns"]),
                "link": f"https://claude.ai/chat/{uuid}",
                "project": project or "",
                "chars": len(body or ""),
            })
            n += 1
        report.append(f"- claude.ai `{b['server']}` ({b['label']}): {n} chats from {path}")


# ---------- supporting evidence: memory notes and skills ----------

def frontmatter(text):
    m = re.match(r"---\s*\n(.*?)\n---", text, re.S)
    out = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line and not line.startswith(" "):
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip().strip('"')
    return out


def collect_support(cfg, out_rows, report):
    n_mem = 0
    for f in glob.glob(os.path.join(PROJECTS, "*", "memory", "*.md")):
        if os.path.basename(f) == "MEMORY.md":
            continue
        text = open(f, encoding="utf-8", errors="ignore").read()
        fm = frontmatter(text)
        body = re.sub(r"^---.*?---", "", text, flags=re.S)
        mtime = datetime.fromtimestamp(os.path.getmtime(f), timezone.utc).isoformat()[:19]
        out_rows.append({
            "id": f"memory:{os.path.basename(os.path.dirname(os.path.dirname(f)))}/{os.path.basename(f)}",
            "source": "memory", "account": os.path.basename(os.path.dirname(os.path.dirname(f))),
            "title": fm.get("name") or os.path.basename(f), "first": mtime, "last": mtime,
            "continued": False, "n_user_turns": 1,
            "user_turns": [{"kind": "note", "text": clean((fm.get("description", "") + " " + body), cfg["memory_chars"])}],
            "claude_last": "", "tools": {}, "mcp_servers": {}, "skills_used": {}, "files_written": [],
            "commands": {}, "domains": {}, "platforms": platform_hits(text, cfg["platforms"]),
            "personal_score": personal_flag(text, cfg["personal_patterns"]),
            "link": f, "chars": len(text),
        })
        n_mem += 1
    n_sk = 0
    roots = [os.path.join(HOME, ".claude", "skills")] + [os.path.expanduser(p) for p in cfg.get("extra_skill_roots", [])]
    for root in roots:
        for f in glob.glob(os.path.join(root, "*", "SKILL.md")):
            text = open(f, encoding="utf-8", errors="ignore").read()
            fm = frontmatter(text)
            mtime = datetime.fromtimestamp(os.path.getmtime(f), timezone.utc).isoformat()[:19]
            out_rows.append({
                "id": f"skill:{os.path.basename(os.path.dirname(f))}",
                "source": "skill", "account": root,
                "title": fm.get("name") or os.path.basename(os.path.dirname(f)),
                "first": mtime, "last": mtime, "continued": False, "n_user_turns": 1,
                "user_turns": [{"kind": "skill", "text": clean(fm.get("description", "") + " " + text[:3000], cfg["memory_chars"])}],
                "claude_last": "", "tools": {}, "mcp_servers": {}, "skills_used": {}, "files_written": [],
                "commands": {}, "domains": {}, "platforms": platform_hits(text, cfg["platforms"]),
                "personal_score": 0, "link": f, "chars": len(text),
            })
            n_sk += 1
    report.append(f"- memory notes: {n_mem}; installed skills: {n_sk}")


# ---------- extra sources (ChatGPT export, transcripts, Slack/Teams, email, calendar) ----------
# Any tool can feed the matrix by writing JSONL in this shape (one conversation, thread, meeting or
# email thread per line); the job-transition skill's importers do. Required: id, source, title,
# user_turns (list of {"kind", "text"} written or said by the owner). Optional: account, first,
# last, claude_last, link, platforms. Everything else is filled in here.

def collect_extra(cfg, folder, since, out_rows, report):
    for f in sorted(glob.glob(os.path.join(folder, "*.jsonl"))):
        n, bad = 0, 0
        for line in open(f, encoding="utf-8", errors="ignore"):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                assert r.get("id") and r.get("source") and isinstance(r.get("user_turns"), list)
            except Exception:
                bad += 1
                continue
            if since and (r.get("last") or r.get("first") or "") < since:
                continue
            turns = [{"kind": t.get("kind", "typed"), "text": clean(t.get("text", ""), cfg["turn_chars"])}
                     for t in r["user_turns"] if isinstance(t, dict) and t.get("text", "").strip()]
            if not turns:
                continue
            all_user = "\n".join(t["text"] for t in turns)
            out_rows.append({
                "id": r["id"], "source": r["source"], "account": r.get("account", r["source"]),
                "title": r.get("title") or clean(turns[0]["text"], 80),
                "first": (r.get("first") or "")[:19], "last": (r.get("last") or r.get("first") or "")[:19],
                "continued": False, "n_user_turns": len(turns), "user_turns": turns,
                "claude_last": clean(r.get("claude_last", ""), cfg["claude_chars"]),
                "tools": {}, "mcp_servers": {}, "skills_used": {}, "files_written": [], "commands": {},
                "domains": dict(Counter(d.lower() for d in URL_RE.findall(all_user)).most_common(15)),
                "platforms": r.get("platforms") or platform_hits(all_user + " " + (r.get("title") or ""), cfg["platforms"]),
                "personal_score": personal_flag(all_user[:20000], cfg["personal_patterns"]),
                "link": r.get("link", ""), "chars": len(all_user),
            })
            n += 1
        report.append(f"- extra source {os.path.basename(f)}: {n} records" + (f" ({bad} malformed lines skipped)" if bad else ""))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="run folder for corpus.jsonl and later outputs")
    ap.add_argument("--scope", choices=["all", "work"], default="all",
                    help="work = leave out conversations that look personal (health, car, politics...)")
    ap.add_argument("--since", default="", help="only conversations changed on or after YYYY-MM-DD")
    ap.add_argument("--no-support", action="store_true", help="skip memory notes and skills")
    ap.add_argument("--allow-missing-claude-ai", action="store_true",
                    help="collect even when a claude.ai bridge cache is missing (the matrix will lack those chats)")
    ap.add_argument("--extra-sources", default="",
                    help="folder of *.jsonl records from other tools (ChatGPT export, transcripts, Slack, email, calendar)")
    args = ap.parse_args()
    cfg = load_config()
    # Hard dependency: the claude-ai-connector bridges. Stop rather than build a matrix that
    # silently leaves out every claude.ai chat.
    missing = [b["server"] for b in cfg.get("claude_ai_bridges", [])
               if not os.path.exists(os.path.expandvars(os.path.expanduser(b["cache"])))]
    if (missing or not cfg.get("claude_ai_bridges")) and not args.allow_missing_claude_ai:
        print("STOP: the claude.ai side is not in place "
              f"({'no bridges in config.json' if not cfg.get('claude_ai_bridges') else 'no cache for ' + ', '.join(missing)}).")
        print("Run scripts/check_deps.py and fix it with the claude-ai-connector skill, or pass "
              "--allow-missing-claude-ai to collect without those chats.")
        sys.exit(2)
    os.makedirs(args.out, exist_ok=True)
    rows, report = [], []
    collect_code(cfg, args.since, rows)
    report.insert(0, f"- Claude Code sessions with user turns: {sum(1 for r in rows if r['source']=='claude-code')}")
    collect_claude_ai(cfg, args.since, rows, report)
    if not args.no_support:
        collect_support(cfg, rows, report)
    if args.extra_sources:
        if not os.path.isdir(args.extra_sources):
            print(f"STOP: --extra-sources folder not found: {args.extra_sources}")
            sys.exit(2)
        collect_extra(cfg, args.extra_sources, args.since, rows, report)
    threshold = cfg["personal_threshold"]
    for r in rows:
        r["personal"] = r["personal_score"] >= threshold
    kept = [r for r in rows if not (args.scope == "work" and r["personal"])]
    kept.sort(key=lambda r: r["last"] or "")
    with open(os.path.join(args.out, "corpus.jsonl"), "w", encoding="utf-8") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    by_src = Counter(r["source"] for r in kept)
    plat = Counter()
    for r in kept:
        for p in r["platforms"]:
            plat[p] += 1
    lines = ["# Collect report", "", f"Run: {datetime.now().isoformat(timespec='minutes')}  scope: {args.scope}  since: {args.since or 'all time'}", ""]
    lines += report
    lines += ["", f"Kept {len(kept)} of {len(rows)} records "
              f"({sum(1 for r in rows if r['personal'])} flagged personal"
              f"{', left out' if args.scope == 'work' else ', kept and marked'})", ""]
    lines += ["| Source | Records |", "|---|---|"] + [f"| {k} | {v} |" for k, v in by_src.most_common()]
    lines += ["", "| Platform | Conversations mentioning it |", "|---|---|"] + [f"| {k} | {v} |" for k, v in plat.most_common()]
    with open(os.path.join(args.out, "collect_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
