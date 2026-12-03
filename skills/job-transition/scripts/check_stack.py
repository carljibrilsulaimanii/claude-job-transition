"""
check_stack.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/check_stack.py). Run with Python 3:
           python -I check_stack.py
What:    Checks everything the job-transition skill depends on before a run, and prints
         PASS / WARN / FAIL with the fix for each:
           skills    job-search, capabilities-matrix, github-guide-repo, claude-ai-connector
                     (and runs capabilities-matrix's own check_deps.py for the claude.ai bridges)
           tools     git, gh (signed in), python packages (openpyxl, python-docx optional)
           github    the account in config, a no-reply commit email, the job-search repo clone
                     and its daily sync log; the skills update check (sync_skills.py) log
           workspace the workspace folders, the private deny list, the master record
           sources   each enabled source in config (ChatGPT export path, transcript folders)
         Connectors that live inside Claude (Slack/Teams, Gmail/Outlook, calendar, Granola,
         Indeed, LinkedIn) can't be seen from Python: SKILL.md phase 0 checks those with ToolSearch.
Why:     The orchestrator touches four skills, two CLIs and up to ten data sources. One check up
         front beats finding a missing piece halfway through phase 7.
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
SKILLS = os.path.join(HOME, ".claude", "skills")
fails = 0


def say(level, msg):
    global fails
    if level == "FAIL":
        fails += 1
    print(f"{level:5} {msg}")


def run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return p.returncode, (p.stdout + p.stderr).strip()
    except Exception as e:
        return 99, str(e)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    cfg_path = os.path.join(SKILL, "config.json")
    if not os.path.exists(cfg_path):
        say("FAIL", "config.json missing: copy config.example.json to config.json and fill it in (SKILL.md phase 0)")
        sys.exit(1)
    cfg = json.load(open(cfg_path, encoding="utf-8"))

    print("== skills")
    for s, why in [("job-search", "phase 9 job search and the tracker"),
                   ("capabilities-matrix", "phases 1-2 evidence and matrix"),
                   ("pay-evaluation", "phase 3 pay range from the workload"),
                   ("github-guide-repo", "phases 4-5 repo ideas list and guide repos"),
                   ("claude-ai-connector", "claude.ai chats for phases 1-2")]:
        roots = [os.path.join(SKILLS, s)] + [os.path.join(os.path.expanduser(r), s) for r in cfg.get("extra_skill_roots", [])]
        hit = next((r for r in roots if os.path.exists(os.path.join(r, "SKILL.md"))), None)
        say("PASS" if hit else "FAIL", f"{s}: {hit or 'not installed'} ({why})")
    deps = os.path.join(SKILLS, "capabilities-matrix", "scripts", "check_deps.py")
    if os.path.exists(deps):
        code, out = run([sys.executable, "-I", deps])
        for line in out.splitlines():
            if line.startswith(("PASS", "FAIL")):
                say(line[:4].strip(), "  matrix: " + line[4:].strip())

    print("== tools")
    for t in ("git", "gh"):
        say("PASS" if shutil.which(t) else "FAIL", f"{t} on PATH" if shutil.which(t) else f"{t} not found: install it")
    conn = (cfg.get("github") or {}).get("connection", "")
    if shutil.which("gh"):
        code, out = run(["gh", "auth", "status"])
        need = "FAIL" if conn in ("gh", "") else "WARN"
        say("PASS" if code == 0 else need, "gh signed in" if code == 0 else
            "gh not signed in: run `gh auth login`" + ("" if need == "FAIL" else f" (only needed if you switch from '{conn}')"))
    say("PASS" if conn in ("mcp", "gh", "chrome") else "INFO",
        f"GitHub connection: {conn}" if conn else "GitHub connection not chosen yet: phase 5 asks (MCP, gh/API or Chrome)")
    for mod, need in (("openpyxl", "FAIL"), ("docx", "WARN")):
        try:
            __import__(mod)
            say("PASS", f"python package {mod}")
        except ImportError:
            import site
            sys.path.append(site.getusersitepackages())
            try:
                __import__(mod)
                say("PASS", f"python package {mod} (user site)")
            except ImportError:
                say(need, f"python package {mod} missing: pip install {'python-docx' if mod == 'docx' else mod}")

    print("== github")
    gh = cfg.get("github", {})
    say("PASS" if gh.get("user") else "FAIL", f"GitHub account: {gh.get('user') or 'not set in config.github.user'}")
    em = gh.get("commit_email", "")
    say("PASS" if em.endswith("users.noreply.github.com") else "WARN",
        f"commit email {em or '(not set)'}" + ("" if em.endswith("users.noreply.github.com") else
                                               ": use the GitHub no-reply address so commits don't expose a work email"))
    clone = os.path.expanduser(gh.get("job_search_repo_clone", ""))
    say("PASS" if clone and os.path.isdir(os.path.join(clone, ".git")) else "WARN",
        f"job-search repo clone: {clone or 'not set'}")
    log = os.path.join(SKILLS, "job-search-sync.log")
    if os.path.exists(log):
        last = open(log, encoding="utf-8", errors="ignore").read().strip().splitlines()[-1:]
        say("PASS" if last and "ERROR" not in last[0] else "WARN", f"job-search daily sync, last line: {last[0] if last else '(empty)'}")
    else:
        say("WARN", "no job-search sync log: the daily GitHub sync isn't scheduled (job-search scripts/sync-from-github.ps1)")
    jlog = os.path.join(SKILLS, "job-transition-sync.log")
    if os.path.exists(jlog):
        import datetime
        lines = open(jlog, encoding="utf-8", errors="ignore").read().strip().splitlines()
        starts = [i for i, l in enumerate(lines) if "== check started" in l]
        run_lines = lines[starts[-1]:] if starts else lines[-10:]
        bad = [l for l in run_lines if "ERROR" in l or "SKIPPED" in l]
        try:
            age = (datetime.datetime.now() - datetime.datetime.strptime(run_lines[0][:19], "%Y-%m-%d %H:%M:%S")).days
        except Exception:
            age = 99
        say("WARN" if bad or age > 2 else "PASS",
            f"skills update check: last run {run_lines[0][:16] if run_lines else '?'}"
            + (f", {len(bad)} ERROR/SKIPPED line(s): sync_skills.py --last" if bad else "")
            + (" (more than 2 days ago: is the daily task registered? sync_skills.py --print-schedule)" if age > 2 else ""))
    else:
        say("WARN", "skills update check has never run: python -I scripts/sync_skills.py, then --print-schedule")

    print("== workspace")
    ws = os.path.expanduser(cfg.get("workspace", ""))
    say("PASS" if ws and os.path.isdir(ws) else "FAIL", f"workspace {ws or '(not set)'}")
    deny = os.path.expanduser(cfg.get("deny_list", ""))
    say("PASS" if deny and os.path.exists(deny) else "FAIL",
        f"private deny list {deny or '(not set)'}" + ("" if deny and os.path.exists(deny) else ": create it (phase 0)"))
    if ws and deny and os.path.commonpath([os.path.abspath(ws), os.path.abspath(deny)]) != os.path.abspath(ws):
        say("WARN", "deny list sits outside the workspace; keep it out of every repo either way")
    rec = os.path.expanduser(cfg.get("master_record", ""))
    say("PASS" if rec and os.path.exists(rec) else "WARN", f"master record {rec or '(not set)'} (needed from phase 7)")

    print("== sources")
    src = cfg.get("sources", {})
    for p in src.get("chatgpt_exports", []):
        p = os.path.expanduser(p)
        say("PASS" if os.path.exists(p) else "WARN", f"ChatGPT export {p}")
    for p in src.get("transcript_folders", []):
        p = os.path.expanduser(p)
        say("PASS" if os.path.isdir(p) else "WARN", f"transcripts {p}")
    for name in ("slack", "teams", "email", "calendar", "granola"):
        if src.get(name, {}).get("enabled"):
            say("INFO", f"{name}: enabled; confirm its connector tools with ToolSearch in phase 0")

    print(f"\n{'Ready.' if not fails else str(fails) + ' FAIL line(s): fix them before phase 1.'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
