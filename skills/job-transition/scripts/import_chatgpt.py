"""
import_chatgpt.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/import_chatgpt.py). Run with Python 3:
           python -I import_chatgpt.py --export "<folder or conversations.json>" --out <workspace>/sources
What:    Reads a ChatGPT data export (Settings > Data controls > Export data: the zip holds
         conversations.json, or conversations-000.json, -001.json ... shards) and writes
         <out>/chatgpt.jsonl in the capabilities-matrix extra-source format: one record per chat,
         holding what the person typed on the chat's final branch, the assistant's last reply,
         dates and the chatgpt.com link. Several exports can be passed; the newest copy of a chat wins.
Why:     Years of work often happened in ChatGPT before Claude. The capabilities matrix and the
         guide search need that history too, read the same way as Claude chats.

Only text the person typed (and file names they attached) is kept from the user side. Tool output,
hidden reasoning and browsing results are dropped.
"""
import argparse, glob, json, os, sys
from datetime import datetime, timezone


def iso(ts):
    try:
        return datetime.fromtimestamp(float(ts), timezone.utc).isoformat()[:19]
    except Exception:
        return ""


def msg_text(msg):
    c = (msg or {}).get("content") or {}
    parts = c.get("parts") or []
    out = []
    for p in parts:
        if isinstance(p, str):
            out.append(p)
        elif isinstance(p, dict):
            if p.get("content_type") == "audio_transcription" and p.get("text"):
                out.append(p["text"])
            elif p.get("name"):
                out.append(f"[file {p['name']}]")
    if not out and isinstance(c.get("text"), str) and c.get("content_type") == "text":
        out.append(c["text"])
    for a in ((msg.get("metadata") or {}).get("attachments") or []):
        if a.get("name"):
            out.append(f"[file {a['name']}]")
    return "\n".join(t for t in out if t and t.strip())


def final_branch(conv):
    """Messages on the branch that ends at current_node, root first (drops edited-away retries)."""
    mapping = conv.get("mapping") or {}
    node = conv.get("current_node")
    chain = []
    seen = set()
    while node and node in mapping and node not in seen:
        seen.add(node)
        m = mapping[node].get("message")
        if m:
            chain.append(m)
        node = mapping[node].get("parent")
    return list(reversed(chain))


def load_export(path):
    files = []
    if os.path.isdir(path):
        files = sorted(glob.glob(os.path.join(path, "conversations*.json")))
    elif os.path.isfile(path):
        files = [path]
    convs = []
    for f in files:
        data = json.load(open(f, encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("conversations") or []
        convs.extend(data)
    return convs, files


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--export", action="append", required=True,
                    help="export folder (with conversations*.json) or a conversations.json file; repeatable")
    ap.add_argument("--out", required=True, help="sources folder; writes chatgpt.jsonl there")
    ap.add_argument("--account", default="ChatGPT")
    ap.add_argument("--max-turn-chars", type=int, default=4000)
    args = ap.parse_args()
    best = {}
    total_files = 0
    for p in args.export:
        convs, files = load_export(p)
        total_files += len(files)
        if not files:
            print(f"WARN: no conversations*.json found at {p}")
        for c in convs:
            cid = c.get("conversation_id") or c.get("id")
            if not cid:
                continue
            if cid in best and (best[cid].get("update_time") or 0) >= (c.get("update_time") or 0):
                continue
            best[cid] = c
    os.makedirs(args.out, exist_ok=True)
    out_path = os.path.join(args.out, "chatgpt.jsonl")
    n_out, n_empty = 0, 0
    with open(out_path, "w", encoding="utf-8") as f:
        for cid, c in sorted(best.items(), key=lambda kv: kv[1].get("create_time") or 0):
            branch = final_branch(c)
            user, last_assistant = [], ""
            for m in branch:
                role = (m.get("author") or {}).get("role")
                txt = msg_text(m)
                if not txt:
                    continue
                if role == "user":
                    user.append({"kind": "typed", "text": txt[: args.max_turn_chars]})
                elif role == "assistant" and (m.get("content") or {}).get("content_type") == "text":
                    last_assistant = txt
            if not user:
                n_empty += 1
                continue
            rec = {
                "id": f"chatgpt:{cid}", "source": "chatgpt", "account": args.account,
                "title": c.get("title") or "", "first": iso(c.get("create_time")),
                "last": iso(c.get("update_time") or c.get("create_time")),
                "user_turns": user, "claude_last": last_assistant[:3000],
                "link": f"https://chatgpt.com/c/{cid}",
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n_out += 1
    print(f"Read {total_files} export file(s), {len(best)} distinct chats; wrote {n_out} to {out_path} "
          f"({n_empty} had no typed messages).")


if __name__ == "__main__":
    main()
