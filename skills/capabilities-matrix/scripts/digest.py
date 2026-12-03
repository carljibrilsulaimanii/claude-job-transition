"""
digest.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the capabilities-matrix skill (scripts/digest.py). Run with Python 3:
           python -I digest.py --run <run folder> [--sources claude-code,claude.ai,memory,skill]
                                [--refresh] [--batch-chars 60000]
What:    Turns <run>/corpus.jsonl into reading batches: <run>/batches/batch_NNN.md, each a set of
         compact conversation digests (title, dates, platforms, tools, files written, the user's
         asks, Claude's closing reply). Continued Claude Code sessions (same title, one picking up
         where the last ran out of room) are merged into one digest. Writes <run>/batches/index.json
         with the conversation ids in each batch and its status (todo / done).
         --refresh keeps batches already marked done and only batches conversations that are new or
         changed since they were read, so a later run reads only what's new.
Why:     The reading pass is the expensive part. Small, dense digests let it see every conversation
         once, in date order, without loading raw transcripts.
"""
import argparse, json, os, sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def load_config():
    with open(os.path.join(SKILL, "config.json"), encoding="utf-8") as f:
        return json.load(f)


def fmt_counts(d, n=8):
    items = sorted(d.items(), key=lambda kv: -kv[1])[:n]
    return ", ".join(f"{k} ({v})" for k, v in items) if items else "-"


def group_rows(rows):
    """Merge Claude Code sessions that continue one another (same folder + title)."""
    groups = OrderedDict()
    for r in rows:
        if r["source"] == "claude-code":
            key = ("code", r["account"], (r["title"] or "").strip().lower())
        else:
            key = ("one", r["id"])
        groups.setdefault(key, []).append(r)
    merged = []
    for parts in groups.values():
        if len(parts) == 1:
            g = dict(parts[0])
            g["ids"] = [g["id"]]
            merged.append(g)
            continue
        parts.sort(key=lambda r: r["first"] or "")
        g = dict(parts[0])
        g["ids"] = [p["id"] for p in parts]
        g["first"] = parts[0]["first"]
        g["last"] = max(p["last"] or "" for p in parts)
        g["n_user_turns"] = sum(p["n_user_turns"] for p in parts)
        g["user_turns"] = [t for p in parts for t in p["user_turns"]]
        g["claude_last"] = parts[-1]["claude_last"]
        for k in ("tools", "mcp_servers", "skills_used", "commands", "domains", "platforms"):
            acc = {}
            for p in parts:
                for kk, vv in (p.get(k) or {}).items():
                    acc[kk] = acc.get(kk, 0) + vv
            g[k] = acc
        files = []
        for p in parts:
            files += [f for f in p.get("files_written", []) if f not in files]
        g["files_written"] = files[:30]
        g["chars"] = sum(p["chars"] for p in parts)
        merged.append(g)
    return merged


def digest(g, max_turns):
    asks = []
    seen = set()
    for t in g["user_turns"]:
        k = t["text"][:160]
        if k in seen:
            continue
        seen.add(k)
        # the desktop app logs most prompts as both typed and queued, so only artifact comments get a label
        label = "(artifact comment) " if t["kind"] == "artifact comment" else ""
        asks.append(label + t["text"])
    if len(asks) > max_turns:
        head, tail = asks[: max_turns - 6], asks[-6:]
        asks = head + [f"... {len(asks) - max_turns} more asks not shown ..."] + tail
    files = [f.split("/")[-1] for f in g.get("files_written", [])][:12]
    lines = [f"### {g['ids'][0]}" + (f"  (+{len(g['ids']) - 1} continued sessions)" if len(g["ids"]) > 1 else ""),
             f"**{g['title']}**  ",
             f"{g['source']} | {g['account']} | {g['first'][:10]} to {g['last'][:10]} | asks: {g['n_user_turns']}"
             + (" | PERSONAL?" if g.get("personal") else ""),
             f"Platforms: {fmt_counts(g.get('platforms', {}), 10)}"]
    if g["source"] == "claude-code":
        lines.append(f"Tools: {fmt_counts(g.get('tools', {}), 10)} | MCP: {fmt_counts(g.get('mcp_servers', {}), 6)}"
                     f" | Skills run: {fmt_counts(g.get('skills_used', {}), 5)}")
        if files:
            lines.append("Files written: " + ", ".join(files))
        if g.get("commands"):
            lines.append("Commands: " + fmt_counts(g["commands"], 8))
    if g.get("domains"):
        lines.append("Sites: " + fmt_counts(g["domains"], 8))
    label = {"memory": "Note", "skill": "Skill description", "transcript": "What the owner said",
             "slack": "Messages the owner wrote", "teams": "Messages the owner wrote",
             "email": "Emails the owner sent", "calendar": "Meetings"}.get(g["source"], "Asks")
    lines.append(f"{label}:")
    for i, a in enumerate(asks, 1):
        lines.append(f"{i}. {a}")
    if g.get("claude_last"):
        lines.append(f"Claude's last reply: {g['claude_last']}")
    return "\n".join(lines) + "\n"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--sources", default="all",
                    help="comma list of sources to batch (claude-code, claude.ai, memory, skill, chatgpt, "
                         "transcript, slack, teams, email, calendar...) or all")
    ap.add_argument("--batch-chars", type=int, default=0)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-personal", action="store_true", help="leave out records flagged personal")
    args = ap.parse_args()
    cfg = load_config()
    limit = args.batch_chars or cfg["batch_chars"]
    srcs = set(args.sources.split(","))
    bdir = os.path.join(args.run, "batches")
    os.makedirs(bdir, exist_ok=True)
    idx_path = os.path.join(bdir, "index.json")
    index = json.load(open(idx_path, encoding="utf-8")) if (args.refresh and os.path.exists(idx_path)) else {"batches": []}

    read_ids = {}  # id -> last timestamp it was read at
    if args.refresh:
        for b in index["batches"]:
            if b["status"] == "done":
                for cid, last in b["conversations"].items():
                    read_ids[cid] = last
        index["batches"] = [b for b in index["batches"] if b["status"] == "done"]
        for f in os.listdir(bdir):
            if f.startswith("batch_") and not any(b["file"] == f for b in index["batches"]):
                os.remove(os.path.join(bdir, f))
    else:
        for f in os.listdir(bdir):
            if f.startswith("batch_"):
                os.remove(os.path.join(bdir, f))

    rows = [json.loads(l) for l in open(os.path.join(args.run, "corpus.jsonl"), encoding="utf-8")]
    rows = [r for r in rows if ("all" in srcs or r["source"] in srcs) and not (args.skip_personal and r.get("personal"))]
    groups = group_rows(rows)
    todo = [g for g in groups if read_ids.get(g["ids"][0]) != g["last"]]
    # code + chat first (they carry the work), memory + skills last (supporting evidence)
    order = {"claude-code": 0, "claude.ai": 0, "chatgpt": 0, "transcript": 1, "slack": 1, "teams": 1,
             "email": 1, "calendar": 2, "memory": 2, "skill": 3}
    todo.sort(key=lambda g: (order.get(g["source"], 3), g["first"] or ""))

    n = len(index["batches"])
    cur, cur_ids, size = [], OrderedDict(), 0

    def flush():
        nonlocal n, cur, cur_ids, size
        if not cur:
            return
        n += 1
        name = f"batch_{n:03d}.md"
        head = (f"# Batch {n:03d}: {len(cur_ids)} conversations\n\n"
                "Read every digest. Extract atomic capabilities with scripts/add_evidence.py, following "
                "references/extraction.md. conv_id = the id after ### (any id in a merged group works).\n\n")
        with open(os.path.join(bdir, name), "w", encoding="utf-8") as f:
            f.write(head + "\n".join(cur))
        index["batches"].append({"file": name, "status": "todo", "conversations": dict(cur_ids), "chars": size})
        cur, cur_ids, size = [], OrderedDict(), 0

    for g in todo:
        d = digest(g, cfg["max_turns_per_conversation"])
        if size + len(d) > limit and cur:
            flush()
        cur.append(d)
        for cid in g["ids"]:
            cur_ids[cid] = g["last"]
        size += len(d)
    flush()
    with open(idx_path, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1)
    todo_b = [b for b in index["batches"] if b["status"] == "todo"]
    total_chars = sum(b["chars"] for b in todo_b)
    print(f"{len(groups)} conversations after merging continued sessions; {len(todo)} to read.")
    print(f"{len(todo_b)} batches to read, about {total_chars:,} characters (~{total_chars // 4:,} tokens of reading).")
    print(f"Batches: {bdir}")


if __name__ == "__main__":
    main()
