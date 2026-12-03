<!--
  INSTALL.md -- claude-job-transition
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.0)
  What:    Install steps written for Claude Code. The person pastes this repo's link into a
           Claude Code session; Claude follows these steps.
  Why:     Install should be one pasted link, with every prerequisite checked and nothing
           installed without the person's yes.
-->

# Installing the job transition skills (steps for Claude Code)

The person pasted this repo's link and asked to install it. Follow these steps in order.
Talk in plain language; the person may never have used a terminal. Install nothing on their
computer without a clear yes, and never type a password or token for them.

## 1. Check the plan

These skills run in **Claude Code**, which comes with a paid Claude plan: **Pro ($20 a month)
or higher**. You're running in Claude Code, so this is already met. If the person asks from
claude.ai chat instead, tell them to get the Claude desktop app (https://claude.ai/download),
open its **Code** tab, and paste the link there.

## 2. Check Python

Every script needs **Python 3.9 or newer**. Check with `python --version`, `python3 --version`
and, on Windows, `py -3 --version`. On Windows a bare `python` can be a Microsoft Store
shortcut that prints nothing or opens the Store: treat that as missing.

If it's missing or older than 3.9, ask the person, then install it:

| System | Command |
|---|---|
| Windows | `winget install -e --id Python.Python.3.12` (then open a new terminal) |
| macOS | `brew install python` (no Homebrew: the installer at https://www.python.org/downloads/) |
| Linux | `sudo apt install python3` (or the distribution's package manager) |

## 3. Download the repo

Into a new, empty folder in the session's scratch or temp area:

- with Git: `git clone https://github.com/carljibrilsulaimanii/claude-job-transition.git`
- without Git: download `https://codeload.github.com/carljibrilsulaimanii/claude-job-transition/tar.gz/HEAD`
  with `curl -L -o repo.tar.gz <url>` and unpack it with `tar -xzf repo.tar.gz` (both ship with
  Windows 10 and later and with macOS).

## 4. Check everything else

From the downloaded folder: `python install.py --check`. It lists each prerequisite as OK,
NEED or OPTIONAL, with why it matters and the command that installs it on this system:

| Prerequisite | Needed for | Level |
|---|---|---|
| Git | pushing guides and the portfolio, getting updates | needed |
| Python package `openpyxl` | the capabilities matrix Excel file (phase 2) | needed |
| GitHub CLI `gh` | the simplest way to publish to GitHub (phase 5 can use the GitHub connector or Chrome instead); sign-in with `gh auth login` is done by the person | optional |
| Python package `python-docx` | reading .docx work records | optional |

Show the person the missing ones in a short list (name, what it's for, one line), ask which to
install, and run only those commands. Then run `python install.py --check` again.

Two more the scripts can't see, so mention them:
- **Claude in Chrome** (optional; paid plans, Chrome only): lets Claude use their browser for
  GitHub and job sites: https://chromewebstore.google.com/detail/claude/fcoeoabgfenejglbffodgkkbkcdhcgfn
- **Connectors** in Claude (optional): Slack or Teams, Gmail or Outlook, calendar, Granola,
  Google Drive, Indeed, LinkedIn. Set up later, in phase 0; not needed to install.

## 5. Install

`python install.py`. It copies the three skills into `~/.claude/skills/` (backing up any
existing copy and keeping its `config.json`), creates each `config.json` from its example, and
downloads the other skills the phases use (claude-ai-connector, github-guide-repo, job-search)
from their public GitHub repos. Report what it printed in two or three lines. If the person
doesn't want the other skills yet, run `python install.py --no-deps` instead.

## 6. Finish

- Tell the person: new skills load in a **new Claude Code session**. Start one and say
  **"Start my job transition."** Phase 0 fills in `config.json` with them and asks the
  employer-data questions before anything is read.
- Offer the daily update check (it keeps the skills current from GitHub and never overwrites
  their own edits): `python ~/.claude/skills/job-transition/scripts/sync_skills.py --print-schedule`
  prints the one command that schedules it. Register it only on their yes.
- Delete the downloaded folder.
