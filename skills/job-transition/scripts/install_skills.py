"""
install_skills.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/install_skills.py). Run with Python 3:
           python -I install_skills.py                  report: installed / missing / out of date
           python -I install_skills.py --install        install every missing published skill
           python -I install_skills.py --install --include-optional
           python -I install_skills.py --update NAME    replace one installed skill with GitHub's copy
What:    Reads references/skills.json (each skill the phases use and the public GitHub repo and
         folder it is published in), checks ~/.claude/skills (and config extra_skill_roots), and
         for a missing published skill downloads the repo's tarball from GitHub, extracts it into
         a new empty temp folder, and copies only that skill's folder into ~/.claude/skills/<name>.
         Nothing downloaded is run. "Out of date" compares each installed SKILL.md with the
         published one. Skills marked local-only aren't on GitHub yet: they're reported so phase 0
         can offer to publish them (sanitized, without config.json or private files).
Why:     A transition runs on five skills from three repos. One check that sets up what's missing
         from the person's own GitHub beats a page of install steps.
"""
import argparse, hashlib, io, json, os, shutil, sys, tarfile, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
SKILLS = os.path.join(HOME, ".claude", "skills")


def local_path(name, roots):
    for r in roots:
        p = os.path.join(r, name)
        if os.path.exists(os.path.join(p, "SKILL.md")):
            return p
    return None


def fetch_tar(owner, repo):
    url = f"https://codeload.github.com/{owner}/{repo}/tar.gz/HEAD"
    req = urllib.request.Request(url, headers={"User-Agent": "skill-installer"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def published_skill_md(owner, repo, path):
    sub = "" if path in (".", "") else path.rstrip("/") + "/"
    url = f"https://raw.githubusercontent.com/{owner}/{repo}/HEAD/{sub}SKILL.md"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "skill-installer"}), timeout=30) as r:
            return r.read()
    except Exception:
        return None


def install(owner, s, dest):
    data = fetch_tar(owner, s["repo"])
    tmp = tempfile.mkdtemp(prefix="skill-dl-")
    try:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
            for m in tf.getmembers():
                if m.issym() or m.islnk() or ".." in m.name.split("/") or m.name.startswith("/"):
                    continue
                tf.extract(m, tmp)
        top = os.path.join(tmp, os.listdir(tmp)[0])
        src = top if s["path"] in (".", "") else os.path.join(top, *s["path"].split("/"))
        if not os.path.exists(os.path.join(src, "SKILL.md")):
            raise RuntimeError(f"no SKILL.md at {s['repo']}/{s['path']}")
        if os.path.exists(dest):
            backup = dest + ".bak-" + hashlib.sha1(os.urandom(8)).hexdigest()[:6]
            shutil.move(dest, backup)
            print(f"   backed up the old copy to {backup}")
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(".git", ".github", "__pycache__"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--include-optional", action="store_true")
    ap.add_argument("--update")
    ap.add_argument("--no-network", action="store_true", help="skip the GitHub comparison")
    args = ap.parse_args()
    reg = json.load(open(os.path.join(SKILL, "references", "skills.json"), encoding="utf-8"))
    owner = reg["source_owner"]
    cfg_path = os.path.join(SKILL, "config.json")
    extra = json.load(open(cfg_path, encoding="utf-8")).get("extra_skill_roots", []) if os.path.exists(cfg_path) else []
    roots = [SKILLS] + [os.path.expanduser(r) for r in extra]
    missing_required, local_only = [], []
    print(f"{'Skill':22} {'Phases':10} {'State':28} Source")
    for s in reg["skills"]:
        lp = local_path(s["name"], roots)
        src = f"github.com/{owner}/{s['repo']}" + ("" if s["path"] in (".", "") else f"/{s['path']}")
        if s["status"] == "local-only":
            state = "installed, not published" if lp else "MISSING, not published"
            local_only.append(s["name"])
        elif not lp:
            state = "MISSING"
        else:
            state = "installed"
            if not args.no_network:
                pub = published_skill_md(owner, s["repo"], s["path"])
                if pub is None:
                    state = "installed (GitHub unreachable)"
                else:
                    norm = lambda b: b.replace(b"\r\n", b"\n").strip()
                    if norm(pub) != norm(open(os.path.join(lp, "SKILL.md"), "rb").read()):
                        # often expected: the local copy is the person's working version and the
                        # published one is sanitized; never overwrite without --update
                        state = "installed, differs from GitHub"
        print(f"{s['name']:22} {s['phases']:10} {state:28} {src}{'' if s['required'] else '  (optional)'}")
        want = args.update == s["name"] or (args.install and state.startswith("MISSING") and s["status"] == "published"
                                            and (s["required"] or args.include_optional))
        if want:
            dest = os.path.join(SKILLS, s["name"])
            print(f"   installing {s['name']} from {src} ...")
            try:
                install(owner, s, dest)
                print(f"   installed to {dest}. New skills load in the next session.")
            except Exception as e:
                print(f"   FAILED: {e}")
        elif state.startswith("MISSING") and s["required"]:
            missing_required.append(s["name"])
    for b in reg.get("built_in", []):
        print(f"{b['name']:22} {b['phases']:10} {'built in':28} {b['role']}")
    if local_only:
        print("\nNot on GitHub yet: " + ", ".join(local_only) + ". Phase 0 offers to publish them "
              "(sanitized; never config.json, private/ or *.jsonl).")
    if missing_required and not args.install:
        print("Missing required skills: " + ", ".join(missing_required) + ". Run with --install.")
    sys.exit(1 if missing_required and not args.install else 0)


if __name__ == "__main__":
    main()
