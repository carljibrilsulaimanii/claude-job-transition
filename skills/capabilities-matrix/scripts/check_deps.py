"""
check_deps.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the capabilities-matrix skill (scripts/check_deps.py). Run with Python 3:
           python -I check_deps.py
What:    Checks the skill's one hard dependency, the claude-ai-connector skill, before a run:
           1. the claude-ai-connector skill is installed (~/.claude/skills/claude-ai-connector)
           2. every bridge in config.json is registered as an MCP server in ~/.claude.json
           3. every bridge folder has server.py and a cache.sqlite with chats in it, and how old
              the newest chat in the cache is
         Prints PASS / FAIL per check and exits 1 if anything fails.
Why:     Without the connector the matrix silently misses every claude.ai chat, which can be half
         of a person's history. A run must not start until the claude.ai side is in place.

Reads only names from ~/.claude.json (never values: server entries can hold keys) and only counts
and dates from cache.sqlite. Never opens cookie or .env files.
"""
import json, os, sqlite3, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HOME = os.path.expanduser("~")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    cfg = json.load(open(os.path.join(SKILL, "config.json"), encoding="utf-8"))
    ok = True

    conn_skill = os.path.join(HOME, ".claude", "skills", "claude-ai-connector", "SKILL.md")
    if os.path.exists(conn_skill):
        print(f"PASS  claude-ai-connector skill installed ({os.path.dirname(conn_skill)})")
    else:
        ok = False
        print("FAIL  claude-ai-connector skill not installed. Install it first (it ships next to this "
              "skill), then run it to build a bridge for each claude.ai login.")

    servers = {}
    try:
        servers = (json.load(open(os.path.join(HOME, ".claude.json"), encoding="utf-8")).get("mcpServers") or {})
    except Exception as e:
        print(f"WARN  could not read ~/.claude.json ({e.__class__.__name__}); skipping registration check")

    bridges = cfg.get("claude_ai_bridges") or []
    if not bridges:
        ok = False
        print("FAIL  config.json has no claude_ai_bridges. Add one entry per claude.ai login "
              "(server, label, cache) after setting it up with the claude-ai-connector skill.")
    for b in bridges:
        name = b["server"]
        if servers:
            if name in servers:
                print(f"PASS  MCP server '{name}' registered")
            else:
                ok = False
                print(f"FAIL  MCP server '{name}' not registered in ~/.claude.json. Run the claude-ai-connector "
                      f"skill (register.py <folder> {name}).")
        cache = os.path.expandvars(os.path.expanduser(b["cache"]))
        folder = os.path.dirname(cache)
        if not os.path.exists(os.path.join(folder, "server.py")):
            ok = False
            print(f"FAIL  '{name}': no server.py in {folder}. Build the bridge with the claude-ai-connector skill.")
            continue
        if not os.path.exists(cache):
            ok = False
            print(f"FAIL  '{name}': no cache.sqlite yet in {folder}. Call mcp__{name}__sync_chats once.")
            continue
        try:
            con = sqlite3.connect(f"file:{cache}?mode=ro", uri=True)
            n, newest = con.execute("SELECT COUNT(*), MAX(updated_at) FROM chats").fetchone()
        except Exception as e:
            ok = False
            print(f"FAIL  '{name}': cache unreadable ({e.__class__.__name__})")
            continue
        if not n:
            ok = False
            print(f"FAIL  '{name}': cache is empty. Call mcp__{name}__sync_chats, and check the org "
                  "(claude-ai-connector Step 7) if it stays empty.")
        else:
            print(f"PASS  '{name}' ({b.get('label', '')}): {n} chats cached, newest updated {str(newest)[:10]}")

    print("\nAll dependencies in place." if ok else
          "\nFix the FAIL lines before collecting. The claude-ai-connector skill covers every one of them.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
