"""
install.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Repo root of claude-job-transition. Claude Code runs it while following INSTALL.md;
         a person can run it too, from the downloaded repo folder:
           python install.py            check prerequisites, then install the skills
           python install.py --check    check prerequisites only, change nothing
         Options: --skills-dir <folder> (default ~/.claude/skills), --no-deps (don't install the
         other skills the phases use from GitHub).
What:    1. Checks every prerequisite (Python version, Git, GitHub CLI, the openpyxl and
            python-docx packages) and prints, for each one missing, why it matters and the
            command that installs it on this operating system. It installs none of them: Claude
            asks the person first (INSTALL.md).
         2. Copies the three skills in skills/ into the Claude Code skills folder. An existing
            copy is backed up to ~/.claude/skill-backups first; its config.json and private/
            folder are carried over.
         3. Creates config.json from config.example.json in each skill that has one, if missing.
         4. Runs job-transition's install_skills.py --install, which downloads the other skills
            the phases use (claude-ai-connector, github-guide-repo, job-search) from their public
            GitHub repos. Nothing downloaded is run.
Why:     Install should be one pasted link. Claude does the talking; this does the copying and
         checking the same way every time.
"""
import argparse, datetime, os, platform, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
SKILLS = ["job-transition", "capabilities-matrix", "pay-evaluation"]
KEEP = ("config.json", "private")
SYSTEM = platform.system()  # Windows / Darwin / Linux


def how(win, mac, linux):
    return {"Windows": win, "Darwin": mac}.get(SYSTEM, linux)


def check():
    """Returns a list of (level, name, why, fix). level: OK, NEED, OPTIONAL."""
    out = []
    v = sys.version_info
    out.append(("OK" if v >= (3, 9) else "NEED", f"Python {v.major}.{v.minor}",
                "runs every script in the skills",
                how("winget install -e --id Python.Python.3.12", "brew install python",
                    "sudo apt install python3") if v < (3, 9) else ""))
    out.append(("OK" if shutil.which("git") else "NEED", "Git",
                "downloads updates and pushes your guides and portfolio",
                how("winget install -e --id Git.Git", "xcode-select --install   (or: brew install git)",
                    "sudo apt install git")))
    out.append(("OK" if shutil.which("gh") else "OPTIONAL", "GitHub CLI (gh)",
                "the simplest way for Claude to publish guides and the portfolio (phase 5 can use the "
                "GitHub connector or Chrome instead); sign in afterwards with: gh auth login",
                how("winget install -e --id GitHub.cli", "brew install gh",
                    "see https://github.com/cli/cli#installation")))
    for mod, pkg, level, why in (("openpyxl", "openpyxl", "NEED", "writes the capabilities matrix Excel file (phase 2)"),
                                 ("docx", "python-docx", "OPTIONAL", "lets the scripts read .docx work records")):
        try:
            __import__(mod)
            ok = True
        except ImportError:
            ok = False
            try:  # python -I hides the user site, where pip --user installs
                import site
                sys.path.append(site.getusersitepackages())
                __import__(mod)
                ok = True
            except Exception:
                pass
        out.append(("OK" if ok else level, f"Python package {pkg}", why,
                    f'"{sys.executable}" -m pip install --user {pkg}'))
    return out


def force_rmtree(path):
    def onerr(func, p, exc):  # read-only files (git objects) on Windows
        try:
            os.chmod(p, 0o700)
            func(p)
        except Exception:
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=onerr)
    else:
        shutil.rmtree(path, onerror=lambda f, p, e: onerr(f, p, e))


def copy_skill(name, dest_root):
    src = os.path.join(HERE, "skills", name)
    dest = os.path.join(dest_root, name)
    kept = {}
    if os.path.exists(dest):
        backup = os.path.join(HOME, ".claude", "skill-backups", f"{name}-{datetime.datetime.now():%Y%m%d-%H%M%S}")
        os.makedirs(os.path.dirname(backup), exist_ok=True)
        shutil.copytree(dest, backup, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        for k in KEEP:
            if os.path.exists(os.path.join(dest, k)):
                kept[k] = os.path.join(backup, k)
        old = dest + ".install-old"
        if os.path.exists(old):
            force_rmtree(old)
        os.replace(dest, old)  # a rename, so a locked file can't leave a half-deleted folder
        print(f"   backed up the existing {name} to {backup}")
    try:
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    except Exception:
        if os.path.exists(dest + ".install-old") and not os.path.exists(dest):
            os.replace(dest + ".install-old", dest)
        raise
    if os.path.exists(dest + ".install-old"):
        force_rmtree(dest + ".install-old")
    for k, path in kept.items():
        target = os.path.join(dest, k)
        (shutil.copytree if os.path.isdir(path) else shutil.copy2)(path, target)
        print(f"   kept your {name}/{k}")
    ex, cfg = os.path.join(dest, "config.example.json"), os.path.join(dest, "config.json")
    if os.path.exists(ex) and not os.path.exists(cfg):
        shutil.copy2(ex, cfg)
        print(f"   created {name}/config.json from the example: fill it in (Claude does this with you)")
    print(f"OK    {name} -> {dest}")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="check prerequisites only")
    ap.add_argument("--skills-dir", default=os.path.join(HOME, ".claude", "skills"))
    ap.add_argument("--no-deps", action="store_true", help="don't install the other skills from GitHub")
    args = ap.parse_args()

    print("== Prerequisites")
    results = check()
    for level, name, why, fix in results:
        print(f"{level:8} {name}" + ("" if level == "OK" else f": {why}\n         install: {fix}"))
    need = [r for r in results if r[0] == "NEED"]
    if args.check:
        sys.exit(1 if need else 0)
    if sys.version_info < (3, 9):
        print("\nPython 3.9 or newer is required before installing. Install it, then run this again.")
        sys.exit(1)

    print("\n== Skills")
    os.makedirs(args.skills_dir, exist_ok=True)
    for name in SKILLS:
        copy_skill(name, os.path.abspath(os.path.expanduser(args.skills_dir)))

    if not args.no_deps:
        print("\n== Other skills the phases use (from GitHub)")
        script = os.path.join(args.skills_dir, "job-transition", "scripts", "install_skills.py")
        sys.stdout.flush()
        r = subprocess.run([sys.executable, "-I", script, "--install"])
        if r.returncode:
            print("Some skills didn't install (see above). Run install_skills.py --install again later.")

    print("\nDone. New skills load in a new Claude Code session: start one and say "
          "\"Start my job transition.\"")
    if need:
        print("Still missing: " + ", ".join(n for _, n, _, _ in need) + " (commands above).")


if __name__ == "__main__":
    main()
