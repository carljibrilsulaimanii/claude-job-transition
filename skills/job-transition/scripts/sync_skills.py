"""
sync_skills.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/sync_skills.py). Run with Python 3:
           python -I sync_skills.py                  check every installed skill, update the ones GitHub changed
           python -I sync_skills.py --dry-run        report only, change nothing
           python -I sync_skills.py --last           print the most recent run from the log
           python -I sync_skills.py --adopt NAME     replace one installed skill with GitHub's copy
                                                     (backs up the old copy; use for a skill you edited by hand)
           python -I sync_skills.py --print-schedule print the commands that run it daily
What:    The job-transition version of the job-search skill's daily GitHub sync, for every skill the
         phases use (references/skills.json), not one. Once per run, for each published skill that
         is installed:
           1. downloads its repo from GitHub (one download per repo per run) into a new empty temp
              folder; nothing downloaded is run
           2. compares GitHub's skill folder with the installed one, file by file, with line
              endings normalized and per-person files left out (config.json, private/, *.jsonl,
              caches)
           3. if GitHub changed and the installed copy is exactly what the last sync installed,
              backs the installed folder up to ~/.claude/skill-backups, copies GitHub's folder in,
              and puts the per-person files back
         It never overwrites a copy someone edited by hand: if the installed copy differs from
         what the last sync installed (or it was never installed by this sync), it logs SKIPPED
         with the files that differ and leaves it alone until --adopt. It never pushes.
         Every run appends to ~/.claude/skills/job-transition-sync.log. State (what each skill
         looked like when last synced) is ~/.claude/skills/.job-transition-sync-state.json.
Why:     A transition uses up to eight skills from four repos. Fixes land on GitHub (like the
         job-search skill's application-safety rules), and an installed copy that silently falls
         behind repeats mistakes that were already fixed. The job-search skill solved this for
         itself with a daily sync; this does the same for the whole set, without wiping out a
         skill author's own working copies.
"""
import argparse, datetime, fnmatch, hashlib, io, json, os, shutil, sys, tarfile, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
SKILLS = os.path.join(HOME, ".claude", "skills")
LOG = os.path.join(SKILLS, "job-transition-sync.log")
STATE = os.path.join(SKILLS, ".job-transition-sync-state.json")
BACKUPS = os.path.join(HOME, ".claude", "skill-backups")
# Per-person or generated files: never compared, never overwritten, carried over on update.
KEEP = ["config.json", "private", "*.jsonl", "__pycache__", "*.pyc", ".git", ".github", ".DS_Store",
        "*.bak", "*.bak-*"]
RUN_MARK = "== check started"


def log(msg, quiet=False):
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    if not quiet:
        print(line)


def kept(rel):
    parts = rel.replace("\\", "/").split("/")
    return any(fnmatch.fnmatch(p, pat) for p in parts for pat in KEEP)


def hashes(folder):
    out = {}
    if not folder or not os.path.isdir(folder):
        return out
    for root, dirs, files in os.walk(folder):
        for fn in files:
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, folder).replace("\\", "/")
            if kept(rel):
                continue
            data = open(full, "rb").read()
            try:
                data = data.decode("utf-8").replace("\r\n", "\n").encode("utf-8")
            except UnicodeDecodeError:
                pass  # binary: compare as is
            out[rel] = hashlib.sha256(data).hexdigest()
    return out


def diff(a, b):
    return sorted([k for k in a if b.get(k) != a[k]] + [k for k in b if k not in a])


def local_path(name, roots):
    for r in roots:
        p = os.path.join(r, name)
        if os.path.exists(os.path.join(p, "SKILL.md")):
            return p
    return None


def fetch_repo(owner, repo, cache):
    """Download and extract the repo's default branch once per run. Returns (top folder, short sha)."""
    if repo in cache:
        return cache[repo]
    url = f"https://codeload.github.com/{owner}/{repo}/tar.gz/HEAD"
    req = urllib.request.Request(url, headers={"User-Agent": "skill-sync"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read()
    tmp = tempfile.mkdtemp(prefix="skill-sync-")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
        for m in tf.getmembers():
            if m.issym() or m.islnk() or m.name.startswith("/") or ".." in m.name.split("/"):
                continue
            if sys.version_info >= (3, 12):
                tf.extract(m, tmp, filter="data")
            else:
                tf.extract(m, tmp)
    top_name = os.listdir(tmp)[0]
    sha = "HEAD"
    try:  # the commit the download came from, for the log
        api = urllib.request.Request(f"https://api.github.com/repos/{owner}/{repo}/commits/HEAD",
                                     headers={"User-Agent": "skill-sync", "Accept": "application/vnd.github.sha"})
        with urllib.request.urlopen(api, timeout=30) as r:
            sha = r.read().decode().strip()[:7] or "HEAD"
    except Exception:
        pass
    cache[repo] = (tmp, os.path.join(tmp, top_name), sha)
    return cache[repo]


def _force_rmtree(path):
    def onerr(func, p, exc):  # git marks its objects read-only on Windows
        try:
            os.chmod(p, 0o700)
            func(p)
        except Exception:
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=onerr)
    else:
        shutil.rmtree(path, onerror=lambda f, p, e: onerr(f, p, e))


def replace(name, src, dest):
    """Back up dest, swap GitHub's folder in, carry the per-person files over.
    The swap is two renames, so a failure leaves the old folder in place."""
    os.makedirs(BACKUPS, exist_ok=True)
    backup = os.path.join(BACKUPS, f"{name}-{datetime.datetime.now():%Y%m%d-%H%M%S}")
    shutil.copytree(dest, backup, ignore=shutil.ignore_patterns(".git"))
    tmp_new, tmp_old = dest + ".sync-new", dest + ".sync-old"
    for t in (tmp_new, tmp_old):
        if os.path.exists(t):
            _force_rmtree(t)
    shutil.copytree(src, tmp_new, ignore=shutil.ignore_patterns(".git", ".github", "__pycache__"))
    for root, dirs, files in os.walk(dest):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for fn in files:
            full = os.path.join(root, fn)
            rel = os.path.relpath(full, dest)
            if kept(rel):
                target = os.path.join(tmp_new, rel)
                if not os.path.exists(target):
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    shutil.copy2(full, target)
    os.replace(dest, tmp_old)
    try:
        os.replace(tmp_new, dest)
    except Exception:
        os.replace(tmp_old, dest)
        raise
    _force_rmtree(tmp_old)
    return backup


def git(dest, *a):
    import subprocess
    p = subprocess.run(["git", "-C", dest, *a], capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout + p.stderr).strip()


def update_clone(name, dest, q):
    """The installed skill is a git checkout: pull like the job-search sync does, never over local work."""
    code, out = git(dest, "fetch", "--quiet", "origin")
    if code:
        return "error", f"git fetch failed: {out}"
    _, branch = git(dest, "rev-parse", "--abbrev-ref", "HEAD")
    _, local = git(dest, "rev-parse", "HEAD")
    code, remote = git(dest, "rev-parse", f"origin/{branch}")
    if code:
        return "error", f"no origin/{branch}: {remote}"
    if local == remote:
        return "same", remote[:7]
    _, dirty = git(dest, "status", "--porcelain")
    _, base = git(dest, "merge-base", "HEAD", f"origin/{branch}")
    if dirty:
        return "skip", f"GitHub has new commits but the checkout has uncommitted edits; not pulling. Commit or discard them, then rerun."
    if base != local:
        return "skip", f"the checkout has local commits GitHub doesn't have; not pulling. Push or reset them, then rerun."
    code, out = git(dest, "merge", "--ff-only", "--quiet", f"origin/{branch}")
    if code:
        return "error", f"git merge --ff-only failed: {out}"
    return "pulled", f"{local[:7]}..{remote[:7]}"


def print_last():
    if not os.path.exists(LOG):
        print("No sync log yet: the check has never run on this computer.")
        return 1
    lines = open(LOG, encoding="utf-8").read().splitlines()
    starts = [i for i, l in enumerate(lines) if RUN_MARK in l]
    for l in lines[starts[-1] if starts else max(0, len(lines) - 12):]:
        print(l)
    return 0


def print_schedule():
    py = sys.executable
    pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
    script = os.path.abspath(__file__)
    if os.name == "nt":
        exe = pyw if os.path.exists(pyw) else py
        print("Windows: paste into PowerShell once (runs daily at 9:05 AM as you, only while signed in;")
        print("catches up after the computer was off):\n")
        print(f"$a = New-ScheduledTaskAction -Execute '{exe}' -Argument '-I \"{script}\" --quiet'")
        print("$t = New-ScheduledTaskTrigger -Daily -At 9:05am")
        print("$s = New-ScheduledTaskSettingsSet -StartWhenAvailable")
        print("Register-ScheduledTask -TaskName 'Job transition skills - daily GitHub sync' -Action $a -Trigger $t -Settings $s")
    else:
        print("macOS/Linux: add this line with `crontab -e` (daily at 9:05 AM):\n")
        print(f"5 9 * * * {py} -I {script} --quiet")
    return 0


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--adopt", metavar="NAME")
    ap.add_argument("--skill", metavar="NAME", help="check only this skill")
    ap.add_argument("--last", action="store_true")
    ap.add_argument("--print-schedule", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="log only (for the scheduled run)")
    args = ap.parse_args()
    if args.last:
        return print_last()
    if args.print_schedule:
        return print_schedule()

    os.makedirs(SKILLS, exist_ok=True)
    reg = json.load(open(os.path.join(SKILL, "references", "skills.json"), encoding="utf-8"))
    owner = reg["source_owner"]
    cfg_path = os.path.join(SKILL, "config.json")
    cfg = json.load(open(cfg_path, encoding="utf-8")) if os.path.exists(cfg_path) else {}
    roots = [SKILLS] + [os.path.expanduser(r) for r in cfg.get("extra_skill_roots", [])]
    skip = set((cfg.get("auto_update") or {}).get("skip", []))
    state = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {}
    q = args.quiet
    log(RUN_MARK + (" (dry run)" if args.dry_run else ""), q)
    cache, errors, skipped, updated = {}, 0, 0, 0
    try:
        for s in reg["skills"]:
            name = s["name"]
            if args.skill and name != args.skill and args.adopt != name:
                continue
            if args.adopt and name != args.adopt:
                continue
            if s["status"] != "published":
                if not args.skill and not args.adopt:
                    log(f"{name}: not on GitHub yet; nothing to check.", q)
                continue
            if name in skip and args.adopt != name:
                log(f"{name}: skipped by config auto_update.skip.", q)
                continue
            dest = local_path(name, roots)
            if not dest:
                log(f"{name}: not installed{'' if s['required'] else ' (optional)'}; install_skills.py --install adds it.", q)
                continue
            try:
                _, top, sha = fetch_repo(owner, s["repo"], cache)
            except Exception as e:
                errors += 1
                log(f"ERROR: {name}: couldn't download {s['repo']} from GitHub: {e}", q)
                continue
            src = top if s["path"] in (".", "") else os.path.join(top, *s["path"].split("/"))
            if not os.path.exists(os.path.join(src, "SKILL.md")):
                errors += 1
                log(f"ERROR: {name}: no SKILL.md at {s['repo']}/{s['path']} on GitHub.", q)
                continue
            if os.path.isdir(os.path.join(dest, ".git")) and args.adopt != name:
                if args.dry_run:
                    log(f"{name}: git checkout at {dest}; a real run pulls it if GitHub is ahead and it's clean.", q)
                    continue
                kind, msg = update_clone(name, dest, q)
                if kind == "error":
                    errors += 1
                    log(f"ERROR: {name}: {msg}", q)
                elif kind == "skip":
                    skipped += 1
                    log(f"SKIPPED: {name}: {msg}", q)
                elif kind == "pulled":
                    updated += 1
                    log(f"{name}: pulled {msg} from GitHub (git checkout).", q)
                else:
                    log(f"{name}: matches GitHub ({msg}, git checkout).", q)
                continue
            gh, inst = hashes(src), hashes(dest)
            last = (state.get(name) or {}).get("files")
            if gh == inst:
                state[name] = {"sha": sha, "files": gh, "path": dest,
                               "synced_at": f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}"}
                log(f"{name}: matches GitHub ({sha}).", q)
                continue
            if args.adopt == name or (last is not None and inst == last):
                changed = diff(gh, inst)
                if args.dry_run:
                    log(f"{name}: GitHub has an update ({sha}); would change {', '.join(changed)}.", q)
                    continue
                backup = replace(name, src, dest)
                state[name] = {"sha": sha, "files": gh, "path": dest,
                               "synced_at": f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}"}
                updated += 1
                log(f"{name}: updated from GitHub ({sha}). Changed: {', '.join(changed)}. Old copy: {backup}", q)
                continue
            skipped += 1
            edited = diff(gh, inst) if last is None else diff(last, inst)
            if last is None:
                log(f"SKIPPED: {name}: the installed copy differs from GitHub ({sha}) and wasn't installed by "
                    f"this sync, so it may be a working copy. Differs: {', '.join(edited[:8])}"
                    f"{' ...' if len(edited) > 8 else ''}. If it should just follow GitHub: --adopt {name}.", q)
            elif gh == last:
                log(f"SKIPPED: {name}: edited by hand since the last sync ({', '.join(edited[:8])}); "
                    f"GitHub hasn't changed. Put the edits in the repo, or --adopt {name} to drop them.", q)
            else:
                log(f"SKIPPED: {name}: GitHub has an update ({sha}) but the installed copy was edited by hand "
                    f"({', '.join(edited[:8])}). Put the edits in the repo, or --adopt {name} to take "
                    f"GitHub's copy (the old one is backed up).", q)
    finally:
        for tmp, _, _ in cache.values():
            shutil.rmtree(tmp, ignore_errors=True)
        if not args.dry_run:
            json.dump(state, open(STATE, "w", encoding="utf-8"), indent=1)
    log(f"== done: {updated} updated, {skipped} skipped, {errors} errors", q)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
