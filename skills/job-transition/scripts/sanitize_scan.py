"""
sanitize_scan.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/sanitize_scan.py). Run with Python 3:
           python -I sanitize_scan.py --path <folder or file> --deny <private deny list> [--allow-email-domain example.com]
What:    The gate before anything leaves the computer (a GitHub guide repo, the portfolio site, a
         published page). Scans every text file under --path for:
           - the person's private deny list: current/past employer names, coworkers' names,
             customer and vendor account names, internal domains, portal and account IDs
             (one term or /regex/ per line; # comments)
           - secrets (API keys and tokens by known shapes, password assignments)
           - email addresses outside allowed domains, phone numbers
           - Windows and Mac user-folder paths that reveal a username
         Prints file:line hits and exits 1 if anything is found.
Why:     Work done for an employer can be shown as know-how, but never with the employer's data,
         names, IDs or secrets in it. A scan that blocks the push is cheaper than a takedown.

The deny list itself must never be committed or published: keep it in the private part of the
workspace (config.json -> deny_list).
"""
import argparse, os, re, sys

TEXT_EXT = {".md", ".txt", ".html", ".htm", ".css", ".js", ".mjs", ".cjs", ".ts", ".py", ".json", ".yml",
            ".yaml", ".gs", ".sql", ".csv", ".ps1", ".sh", ".xml", ".svg", ".toml", ".ini", ".env", ".hubl"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
SECRETS = [("Stripe key", r"\b[sr]k_(live|test)_[A-Za-z0-9]{10,}"), ("HubSpot private app token", r"\bpat-[a-z]{2,3}\d?-[a-f0-9\-]{20,}"),
           ("GitHub token", r"\bgh[pousr]_[A-Za-z0-9]{20,}"), ("Slack token", r"\bxox[abpr]-[A-Za-z0-9\-]{10,}"),
           ("AWS key", r"\bAKIA[0-9A-Z]{16}\b"), ("Google API key", r"\bAIza[0-9A-Za-z\-_]{30,}"),
           ("JWT", r"\beyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,}"),
           ("Meta token", r"\bEAA[A-Za-z0-9]{40,}"), ("OpenAI/Anthropic key", r"\bsk-(ant-)?[A-Za-z0-9\-_]{30,}"),
           ("password assignment", r"(?i)\b(password|passwd|secret|api[_-]?key|access[_-]?token)\b\s*[:=]\s*['\"]?[^\s'\"<>{}]{8,}")]
EMAIL = re.compile(r"\b[\w.+\-]+@([\w\-]+\.[\w.\-]+)\b")
PHONE = re.compile(r"(?<![\d\-])(?:\+?1[\s.\-]?)?\(?[2-9]\d{2}\)?[\s.\-]\d{3}[\s.\-]\d{4}(?![\d\-])")
USERPATH = re.compile(r"(?i)\b(?:[A-Z]:\\\\?Users\\\\?|/Users/|/home/)([A-Za-z0-9._\-]+)")
SAFE_PHONE = re.compile(r"555[\s.\-]?01\d\d")


def load_deny(path):
    terms = []
    if not path:
        return terms
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if len(line) > 2 and line.startswith("/") and line.endswith("/"):
            terms.append((line, re.compile(line[1:-1], re.I)))
        else:
            terms.append((line, re.compile(r"(?<![A-Za-z0-9])" + re.escape(line) + r"(?![A-Za-z0-9])", re.I)))
    return terms


def files_under(path):
    if os.path.isfile(path):
        yield path
        return
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            if os.path.splitext(fn)[1].lower() in TEXT_EXT or fn in ("README", "LICENSE", ".gitignore"):
                yield os.path.join(root, fn)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", required=True)
    ap.add_argument("--deny", help="private deny list file")
    ap.add_argument("--allow-email-domain", action="append",
                    default=["example.com", "example.org", "example.net", "yourdomain.com", "your-domain.com",
                             "users.noreply.github.com"])
    ap.add_argument("--allow-user", action="append", default=["you", "your-name", "username", "user", "Public"],
                    help="username in a path that is a placeholder")
    ap.add_argument("--no-phones", action="store_true", help="skip the phone check (e.g. for a resume)")
    args = ap.parse_args()
    deny = load_deny(args.deny)
    allow_dom = {d.lower() for d in args.allow_email_domain}
    hits, scanned = [], 0
    for f in files_under(args.path):
        scanned += 1
        try:
            lines = open(f, encoding="utf-8", errors="ignore").read().splitlines()
        except Exception:
            continue
        for n, line in enumerate(lines, 1):
            for label, rx in deny:
                if rx.search(line):
                    hits.append((f, n, f"deny-list term '{label}'", line))
            for label, p in SECRETS:
                if re.search(p, line):
                    hits.append((f, n, label, line))
            for m in EMAIL.finditer(line):
                dom = m.group(1).lower()
                if dom not in allow_dom and not any(dom.endswith("." + a) for a in allow_dom):
                    hits.append((f, n, f"email {m.group(0)}", line))
            if not args.no_phones:
                for m in PHONE.finditer(line):
                    d = re.sub(r"\D", "", m.group(0))[-10:]
                    # 555 as area code or exchange is the reserved fictional range used in docs and tests
                    if not (SAFE_PHONE.search(m.group(0)) or d[:3] == "555" or d[3:6] == "555"):
                        hits.append((f, n, f"phone {m.group(0)}", line))
            for m in USERPATH.finditer(line):
                if m.group(1) not in args.allow_user:
                    hits.append((f, n, f"user folder '{m.group(1)}'", line))
    for f, n, why, line in hits[:300]:
        print(f"{f}:{n}: {why}: {line.strip()[:160]}")
    if len(hits) > 300:
        print(f"... {len(hits) - 300} more")
    print(f"\nScanned {scanned} files: {len(hits)} findings." +
          ("" if deny else " WARNING: no deny list given; employer and people names were not checked."))
    sys.exit(1 if hits or not deny else 0)


if __name__ == "__main__":
    main()
