---
name: job-transition
description: Requires the job-search, capabilities-matrix, pay-evaluation, github-guide-repo and claude-ai-connector skills. Run a whole career transition for one person from the evidence of their real work. Harvest everything they did (Claude Code sessions, claude.ai chats, a ChatGPT export, Slack or Teams, sent email, calendar, meeting transcripts from Granola, Otter or Gemini), build an evidenced capabilities matrix, evaluate their workload against their pay to set their pay range, build the repo ideas list from it, publish sanitized guides of the builds they pick to GitHub, pick three target roles from the evidence and the market, write a master resume plus one tailored resume per role, build a portfolio site, then run the job search with the three resumes. Use whenever the person says they're changing jobs, leaving, laid off, "help me transition", "what roles should I go for", "turn my work into a portfolio", "build my resume from my work", "set up my job search from scratch", or asks where they are in the transition. Phases resume across sessions from a status file. Not for a single job search sweep (job-search) or one guide repo (github-guide-repo) on their own.
---

<!--
  SKILL.md (job-transition)
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.2: pay evaluation is phase 3; repo ideas list before guides)
  What:    Orchestrates five skills into one transition: evidence -> capabilities -> pay range -> repo ideas
           -> guides -> roles -> resumes -> portfolio -> job search. Everything person-specific is in
           config.json (never shipped); GUIDE.md is the person-facing walkthrough.
-->

# Job transition

Eleven phases (0-10), each ending at a check the person approves. The skill owns the order and the
handoffs; the work inside each phase belongs to the skill named. SKILL = this folder, WS = the
workspace from config.json, RUN = the capabilities-matrix run folder (config `matrix_run`).

| Phase | Uses | Output |
|---|---|---|
| 0 Setup and compliance | this skill | config.json, deny list, policy answers |
| 1 Harvest the evidence | importers + connectors | WS/sources/*.jsonl |
| 2 Capabilities matrix | capabilities-matrix (+ claude-ai-connector) | RUN/matrix.xlsx, job_search_handoff.json |
| 3 Pay evaluation | pay-evaluation | WS/private/pay/pay_report.md: pay range from the workload |
| 4 Repo ideas list | github-guide-repo's repo ideas list (+ the matrix) | the ideas doc: ranked candidates the person picks from |
| 5 Sanitized guides to GitHub | github-guide-repo steps 1-6 | public guide repos for the picked rows |
| 6 Pick three target roles | pick_roles.py + job-search tools | WS/roles.json |
| 7 Master + three tailored resumes | job-search tailoring rules + check_resume.py | WS/resumes/ |
| 8 Portfolio site | build_portfolio.py | WS/portfolio/site (GitHub Pages; backup Cloudflare Pages) |
| 9 Job search | job-search | the tracker, applications |
| 10 Keep it current | all | refreshed matrix, ideas list, guides, resumes |

**Skills each phase uses** (`references/skills.json` is the registry; sources are the person's
GitHub, default `carljibrilsulaimanii`):

| Skill | Phases | Published at |
|---|---|---|
| claude-ai-connector | 0, 1, 2, 4 | github.com/carljibrilsulaimanii/claude-code-to-claude-ai-connector |
| capabilities-matrix | 2, 3, 6 | github.com/carljibrilsulaimanii/claude-job-transition (skills/capabilities-matrix) |
| pay-evaluation | 3 | github.com/carljibrilsulaimanii/claude-job-transition (skills/pay-evaluation) |
| github-guide-repo | 4, 5 | github.com/carljibrilsulaimanii/claude-code-skills (skills/github-guide-repo) |
| job-search | 6, 7, 9 | github.com/carljibrilsulaimanii/claude-job-search-indeed-linkedin (skills/job-search) |
| search-chat-sessions, share-skill (optional) | 1, 4 / 0 | github.com/carljibrilsulaimanii/claude-code-skills |
| mindmap-3d (optional) | 2, 8 | github.com/carljibrilsulaimanii/mindmap-3d-skill |
| job-transition (this one) | 0-10 | github.com/carljibrilsulaimanii/claude-job-transition (skills/job-transition) |
| docx, dataviz | 7 / 1, 2 | built in |

**Start every session with** `python -I SKILL/scripts/sync_skills.py --last`, then
`python -I SKILL/scripts/status.py`. The first shows the latest daily update check (see "Keeping the
skills current" below): if it shows an ERROR or a SKIPPED line, say so before anything else, and
don't assume the skills are current. The second shows what's done and the next phase. Mark progress with `status.py --set <phase> <todo|in_progress|done|skipped> --note "..."`.

## Phase 0. Setup and compliance

1. If `SKILL/config.json` doesn't exist, copy `config.example.json` and fill it in with the
   person: name, home metro, remote, LinkedIn, booking link, existing portfolio, workspace (a
   **personal** folder, not a work-synced one), GitHub user and no-reply commit email, guide
   folder, job-search repo clone, and the sources they want read.
2. **Skills.** `python -I SKILL/scripts/install_skills.py` lists every skill the phases use: installed,
   missing, or different from the published copy. `--install` installs missing published ones
   from GitHub (they load in the next session); `--update <name>` replaces one with GitHub's copy
   (backs up the old folder). A local copy that differs is often the person's unsanitized
   working version: show the difference and ask before updating. For job-search, prefer its own
   `scripts/sync-from-github.ps1`. A skill marked "not published" (one the person wrote and
   hasn't shared): offer to publish it to their skills repo with the github-guide-repo or
   share-skill flow, sanitized, shipping `config.example.json` and never `config.json`,
   `private/`, `*.jsonl` or connector ids. Publish only on their yes. A skill installed from
   GitHub has only `config.example.json`: copy it to `config.json` and fill it in.
   Then set up the daily update check (next section): run `sync_skills.py` once by hand, then
   `sync_skills.py --print-schedule` and, with the person's yes, register the daily task it prints.
   Then `python -I SKILL/scripts/check_stack.py`. Fix every FAIL (it says how). Then check the
   connectors Python can't see, with ToolSearch: the claude.ai bridges (`+claude-ai`), and for
   each enabled source its connector (Slack, Teams, Gmail/Outlook, calendar, Granola, Drive), plus
   Indeed and LinkedIn for phases 3 and 9. A missing connector: tell the person how to add it, or turn
   that source off in config.
3. **Compliance first.** Read `references/compliance.md` and go through its phase 0 questions
   with the person (employer device and accounts, handbook clauses, IP/NDA, whether the employer
   knows). Record the answers with `status.py --set 0 ... --note`. If policy forbids a step, skip
   it for the whole transition.
4. Create the **private deny list** (config `deny_list`, inside `WS/private/`): employer and
   former employers' names and domains, products, account and portal IDs, coworkers' full names,
   customer and vendor account names. The person reviews it. It is never committed or published.

## Phase 1. Harvest the evidence

Read `references/sources.md`. For each source enabled in config, newest first, within the
configured window, the person's own words only:

- ChatGPT export: `import_chatgpt.py --export <folder> --out WS/sources`
- Transcripts: gather Granola / Otter / Gemini / Zoom files into the transcript folders, then
  `import_transcripts.py --folder <f> --out WS/sources --owner <label> ...`
- Slack / Teams / email / calendar: through their connectors, saved window by window with
  `add_source_records.py --out WS/sources --source <name> --file <json>`

Claude Code sessions and claude.ai chats need nothing here: phase 2 reads them directly.

**Findings page (required).** Finish with
`python -I SKILL/scripts/harvest_report.py` (writes `WS/reports/harvest/index.html`): records per
source and month, the person's-own-words share, the biggest threads per source, platforms
mentioned, what was scrubbed, and gaps (enabled sources with nothing, empty months, unlabelled
transcripts). Publish it as a **private artifact** (artifact server `guide` topic `pages` once per
session, then `publish_files` with that index.html as `index.html`, title "Harvest Report", icon
`chart`; republish to the same artifact on a re-harvest). Give the person the link, plus a
two-line summary in chat. The page shows titles and counts only, never message text.

## Phase 2. Capabilities matrix

Run the **capabilities-matrix** skill with RUN = config `matrix_run` (scope `all`), and add the
harvested sources to its collect step: `collect.py --out RUN --scope all --extra-sources WS/sources`.
It syncs the claude.ai bridges (claude-ai-connector), batches, reads, builds the matrix and fills
`job_search_handoff.json`. Its own SKILL.md governs reading (cost estimate first, subagents one
or two at a time). If RUN already has read batches, use its refresh path (`digest.py --refresh`)
so only new sources are read.

Done when matrix.xlsx exists, the quality pass is done, and the handoff's search phrases, titles
and resume bullets are filled.

**Findings page (required).** Publish `RUN/site/index.html` (the searchable matrix page
build_matrix.py writes: skills by domain and capability, levels, recency, hands-on, platforms,
evidence with links) as a **private artifact** titled "<Name> Capabilities Matrix", icon `chart`.
Republish to the same artifact after every rebuild. Before publishing, search matrix.json for
customer names, emails and phone numbers and remove them. Give the person the link and the
headline numbers (skills, domains, levels) in chat.

## Phase 3. Pay evaluation

Run the **pay-evaluation** skill with PAY = `WS/private/pay/` and RUN from phase 2. It measures
the workload from the matrix (role mix, traced hours, scope), reviews it with the person (vendor-run
work out, no over-weighting, real hours), records current pay as actually paid, gathers sourced
market data for every role carried plus the role above and below, and runs the five methods into
conservative / market / stretch tiers (its `references/method.md`).

Outputs used later:
- the **pay floor, target and stretch** go into the job-search standing record in phase 9 (and
  phase 6 drops role families whose market tier sits under the floor);
- the **raise-conversation plan**, if the person wants to try for more where they are first.

**Findings in chat, not a page.** Present the result in the conversation: the role mix after
review, current pay as actually paid, the five methods in one table, the three tiers with the
change from current base, variable-pay options, the raise ask, the job-search walk-away and
target, and any "check before using" notes. Don't publish it as an artifact or page.
Pay data stays in `WS/private/`: never committed, published or sent without the person's yes.

## Phase 4. Repo ideas list

Before any guide is built, list everything that could be one. Run the **repo ideas list
procedure of the github-guide-repo skill** (its "Repo ideas list" section, step 0 in some
copies), with two additions from this transition:

1. Its chat-history scan reads the phase 2 corpus, so the harvested ChatGPT, transcript, Slack,
   email and calendar records count too:
   `find-guide-candidates.py --corpus RUN/corpus.jsonl --guides <github.guides_folder> --ideas <github.ideas_doc> --out <scratch>/guide-candidates.md --doc-rows <scratch>/guide-doc-rows.md`
   (sync the claude.ai bridges first; the script reports which sources it read).
2. Cross-check the matrix: every capability row with `hands_on = yes` and outcome `shipped`
   in integrations, automation, tracking, payments, web or AI tooling should map to a candidate
   row, an existing repo, a fold-in, or "not repo material". Add the ones that map to nothing.

Follow that procedure as written for everything else: read every source in full (work records,
systems inventories, code on disk, platform audit logs, memory), file each item in exactly one
section (ranked candidates by readiness, designed but never built, not repo material, fold into
an existing repo, already created), and update the ideas doc (config `github.ideas_doc`). It
builds the list only.

**Findings page (required).** `python -I SKILL/scripts/ideas_page.py --candidates <scratch>/guide-candidates.md`
renders the ideas doc (plus the chat-history scan) into `WS/reports/repo-ideas/index.html`:
tiles for ranked candidates, built-and-ran, designed-only and already published, a jump bar,
every section and table. Publish it as a **private artifact** titled "Repo Ideas", icon `list`
(it names the employer's systems, so it stays private), and republish after each refresh. In
chat, list the top ranked rows with their readiness; **the person picks the rows** that become
guides in phase 5.

## Phase 5. Sanitized guides to GitHub

Guides are proof the person built real systems.

**First, connect GitHub (ask every time it isn't already set).** Ask the person which way Claude
should reach their GitHub, and save the answer as config `github.connection`:

| Option | Check it's ready | If it isn't |
|---|---|---|
| **GitHub MCP connector** | ToolSearch `github` finds GitHub tools (create repository, push files) and a test call (get the signed-in user) works | Claude Desktop: Customize > Connectors > add GitHub and sign in; or add the official GitHub MCP server to Claude Code. Restart the session if the tools don't appear. |
| **API / command line** (`gh` + `git`) | `gh auth status` shows the account in config | The person runs `gh auth login` (browser sign-in) in a terminal; Claude never handles the token. |
| **Chrome browser** (Claude in Chrome, their signed-in github.com) | `list_connected_browsers` / `tabs_context_mcp` return a connected browser, and github.com shows them signed in | No browser connected: tell them to install **Claude in Chrome** from https://chromewebstore.google.com/detail/claude/fcoeoabgfenejglbffodgkkbkcdhcgfn (paid Claude plans; Chrome only), sign in to Claude in it, pin it, then retry. Then sign in to github.com in that Chrome themselves. |

The browser route creates the repo on github.com and adds files with "Add file > Upload files"
or the web editor: fine for README-and-a-few-files guides, slow for large ones (suggest the API
route then). Whatever the route, the person signs in themselves; Claude never types passwords
or tokens.

Then, for each row picked in phase 4, run the **github-guide-repo** skill from its step 1:

1. The skill gathers the real build, removes the employer, writes the click-by-click README and
   runs its own checks. Then this skill's gate:
   `python -I SKILL/scripts/sanitize_scan.py --path <repo folder> --deny <deny list>` must show
   zero findings. Fix the source, never suppress.
2. Push only with the person's yes, per repo, with the no-reply commit email, through the chosen
   connection. Afterwards the skill moves the row to "Already created" in the ideas doc;
   re-render and republish the Repo Ideas page.
3. **GitHub sync of skills**: if the person keeps their skills in a repo (config
   `job_search_repo_clone`), check the job-search skill's daily sync log; and when this skill,
   capabilities-matrix or job-search changed locally, offer to commit them to that repo (never
   config.json, private/ or *.jsonl; the .gitignore covers it).

## Phase 6. Pick three target roles

1. `python -I SKILL/scripts/pick_roles.py --matrix RUN/matrix.json --out WS/roles_candidates.json`
   ranks the role families in `references/role_families.json` by fit (level x recency x hands-on)
   and coverage, with proof and gaps. Add a family when the person's work fits none.
2. Check the top 5-6 against the market with the job-search tools: for each, 2-3 of its search
   phrases on both axes (home metro and remote), last 30 days: count of matching postings,
   typical pay (base), common requirements the person lacks. Drop any family whose pay sits below the phase 3
   walk-away (conservative low) or with near-zero postings.
3. Present a short table: family, fit, coverage, postings local/remote, pay range, top gap. The
   person picks three. Save `WS/roles.json`:
   `{"roles": [{"tag": "REVOPS", "family": "...", "target_title": "...", "titles": [...], "search_phrases": [...], "capabilities": [...], "pitch": "...", "gaps": [...], "pay_band": "...", "resume_file": "resumes/<Name>_<TAG>.docx"}]}`
   Tags are short uppercase words; the job-search tracker shows them on every card.

## Phase 7. Master resume and three tailored resumes

1. **Master record** (`config master_record`, private): every employer with exact titles and
   dates, certifications (earned or pending), education as completed, and `proof_numbers` the
   person confirms they can defend. Build it from their existing resumes and LinkedIn, and ask
   for anything missing. Never invent a fact.
2. **Master resume**: everything true, nothing tailored. Strengthen bullets with the matrix:
   the handoff's resume bullets and the Expert/Advanced skills, each traceable to evidence.
   Confidential employer numbers follow compliance.md (ranges or percentages the person approves).
3. **Three tailored resumes**, one per role in roles.json, following the job-search skill's
   `references/tailoring.md` exactly (reframe, never invent; completeness; the person's format
   defaults). Name them by tag. Make .docx with the docx skill.
4. Gate each one: `python -I SKILL/scripts/check_resume.py --resume <file> --record <master_record>
   --proof RUN/job_search_handoff.json --deny <deny list>`. Zero FAIL; every WARN resolved with
   the person (a [confirm] number is either confirmed into proof_numbers or removed).
5. LinkedIn: draft a headline and About that match the resume the person will send most.

## Phase 8. Portfolio site

Layout follows the person's existing portfolio when they have one (config
`person.existing_portfolio`); the template is modeled on jibrilsulaiman.com: utility links, nav
with a CTA pill, hero with two buttons and a stats strip, About with technical foundation groups,
numbered case studies with stat tiles and Impact / Challenge / Solution / Process / Result /
Platforms, target roles, open-source guides, capability chips, certifications, contact.

1. `gh repo list <user> --visibility=public --json name,description,url,repositoryTopics,updatedAt --limit 200 > WS/portfolio/repos.json`
2. `python -I SKILL/scripts/build_portfolio.py --init --workspace WS --matrix RUN/matrix.json --roles WS/roles.json --repos WS/portfolio/repos.json --record <master_record>`
3. Fill every TODO in `WS/portfolio/portfolio.json` with the person. Case-study numbers come from
   proof_numbers or the matrix evidence; carry nothing over from an old site that isn't backed
   by evidence (check its claims against the matrix and ask).
4. `python -I SKILL/scripts/build_portfolio.py --content WS/portfolio/portfolio.json --out WS/portfolio/site`,
   then `sanitize_scan.py --path WS/portfolio/site --deny <deny list>` (the employer's name is
   allowed in case studies: remove it from the deny list for this scan only if the person agrees
   to name the employer, and keep coworkers and customers in).
5. Show it: publish privately as a claude.ai artifact (`publish_files`, site/index.html as
   index.html) for review, and check it at phone width.
6. Host it (person's choice, config `portfolio.host`):
   - **GitHub Pages** (default, free, custom domain free): push `site/` to the
     `<user>.github.io` repo (or a `portfolio` repo with Pages on), with the person's yes.
   - **Cloudflare Pages** (backup, config `cloudflare-pages`): use it when the person has no
     GitHub account or doesn't want the site there, or their domain's DNS is already at
     Cloudflare. Free: unlimited sites and traffic for a static page, custom domain and HTTPS
     included. The person creates the free account and uploads the `site/` folder themselves at
     https://dash.cloudflare.com (Workers & Pages > Create > Pages > Upload assets), which goes
     live at `<project>.pages.dev`; or they connect the portfolio GitHub repo there so each push
     republishes. Claude never types their Cloudflare password or API token. Custom domain: Pages
     project > Custom domains; simplest when the domain's DNS is managed at Cloudflare.
   - **Netlify**: drag-and-drop the `site/` folder at https://app.netlify.com/drop; the free plan
     is a monthly usage allowance, so it's a third choice.
   - **Lovable**: paste the rendered page or portfolio.json as the starting brief; free plan is
     5 credits a day up to 30 a month, projects are public, no custom domain.
   - Their existing site builder: give them the section copy from portfolio.json.

## Phase 9. Job search with the three resumes

Hand off to the **job-search** skill. Update its standing record first:
- resume versions: the three tags and files from roles.json (plus the master)
- target tracks: the three roles
- capabilities to search: each role's search phrases and titles, and the handoff's phrases
- pay floor, target and walk-away from phase 3's pay report (confirm with the person)

Then run its section 2 sweep: every phrase on both axes, all four passes. Each tracker card's
`tag` names which of the three resumes to send. Interview prep pulls proof from the matrix and
the guides.

## Phase 10. Keep it current

The daily update check keeps the skills themselves current (see "Keeping the skills current").
Weekly while searching: refresh the matrix (capabilities-matrix refresh; new sessions and
sources only), re-run the pay evaluation when the role or an offer changes (phase 3), refresh the repo ideas list (phase 4) and add guides for new builds, fold new proof into the master resume and the three
versions, re-render the portfolio. After each interview debrief (job-search section 10), add
new proof points to the master record.

## Keeping the skills current

Like the job-search skill's daily GitHub sync, but for every skill in `references/skills.json`:
- `scripts/sync_skills.py` downloads each published skill's repo from GitHub (nothing downloaded
  is run), compares it with the installed copy file by file (line endings normalized; per-person
  files such as `config.json`, `private/` and `*.jsonl` are left out and carried over), and
  updates any installed skill GitHub changed. It backs up the old copy to
  `~/.claude/skill-backups` first and logs every run to `~/.claude/skills/job-transition-sync.log`.
  It never pushes.
- A skill installed as a git checkout is updated with `git pull --ff-only`, the same way the
  job-search sync does it, and never over uncommitted edits or local commits.
- It never overwrites a copy edited by hand. It remembers what it last installed
  (`~/.claude/skills/.job-transition-sync-state.json`); if the installed copy changed since then,
  or was never installed by the sync, it logs SKIPPED with the files that differ and leaves it
  alone. `--adopt <name>` takes GitHub's copy anyway (with a backup). A skill author's own working
  copies (they edit locally, then port sanitized changes to GitHub) go in config
  `auto_update.skip` so the log stays quiet.
- Set it up once (phase 0): `sync_skills.py --print-schedule` prints the Windows Task Scheduler
  commands (or the cron line on macOS/Linux) for a daily run. Registering it is a standing change
  on the person's computer: only with their yes. Run it once by hand to check it works.
- `--dry-run` reports without changing anything; `--last` prints the latest run.
- Changes to a published skill go through its repo (edit, commit, push). An edit made only to an
  installed copy that follows GitHub is reported as SKIPPED until it's moved to the repo or dropped.

## Rules that hold in every phase

- Facts only from the record, the evidence, or the person. A missing fact is a question.
- Nothing leaves the computer (push, publish, send, apply) without the sanitize gate where it
  applies and the person's yes for that specific item.
- Work data stays work data: compliance.md decides; the private folder and config.json never
  ship.
- Keep the person's job search off employer accounts unless they say the employer knows.

## Files

| File | What |
|---|---|
| `config.example.json` / `config.json` | per-person settings; config.json is never shipped |
| `GUIDE.md` | the person-facing guide: what happens, what they decide, what it costs |
| `scripts/check_stack.py` | dependencies: skills, gh, git, packages, workspace, sources |
| `scripts/install_skills.py` + `references/skills.json` | which skill each phase uses, where it's published, install or update from GitHub |
| `scripts/sync_skills.py` | daily update check: keeps every installed skill in step with GitHub, never over hand edits |
| `scripts/status.py` | phase status in WS/status.json |
| `scripts/import_chatgpt.py` | ChatGPT export -> sources/chatgpt.jsonl |
| `scripts/import_transcripts.py` | transcript folders -> sources/transcript.jsonl |
| `scripts/add_source_records.py` | gate for Slack/Teams/email/calendar records from connectors |
| `scripts/pick_roles.py` | matrix -> ranked role families |
| `scripts/check_resume.py` | resume vs master record, numbers, style, deny list |
| `scripts/sanitize_scan.py` | the gate before any push or publish |
| `scripts/build_portfolio.py` | portfolio.json draft and static site |
| `scripts/harvest_report.py` | phase 1 findings page (published as an artifact) |
| `scripts/ideas_page.py` | phase 4 findings page from the repo ideas doc (published as an artifact) |
| `references/harvest_template.html`, `references/doc_page_template.html` | the two findings page templates |
| `references/sources.md` | how to gather each source |
| `references/compliance.md` | employer data rules and the publish gate |
| `references/role_families.json` | role families, signals, titles, search phrases |
| `references/portfolio_template.html` | the portfolio layout |
