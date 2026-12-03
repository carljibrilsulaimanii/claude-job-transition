---
name: capabilities-matrix
description: Requires the claude-ai-connector skill. Build an ultra-granular capabilities matrix for one person from everything they have done with Claude - every Claude Code session on this computer and every claude.ai chat reachable through the claude.ai connector (one bridge per claude.ai login), plus memory notes and installed skills - with one row per atomic skill (verb + object + platform), a level computed from evidence depth, recency, a hands-on flag, platforms, and links back to the proving conversations. Outputs Excel, CSV, Markdown, JSON, a filterable page to publish as an artifact, and a job-search handoff (capabilities ranked with search phrases, job titles and proof) that the job-search skill uses to search by capability. Use whenever the user asks for a capabilities matrix, skills matrix, skills inventory, competency map, "everything I can do", "what have I built", proof of skills for a job description, review, promotion, resume, interview prep or a hiring manager, wants their job search seeded with real capabilities, or asks to refresh an earlier matrix. Not for finding one specific past chat (search-chat-sessions) or writing the job description itself.
---

<!--
  SKILL.md (capabilities-matrix)
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.0)
  Companion to the job-search skill: its "Search by capability, not just title" step reads
  job_search_handoff.json from the latest run.
-->

# Capabilities matrix

Reads every conversation the person has had with Claude and turns it into a matrix of atomic,
evidenced capabilities. Five stages: **sync → collect → read → build → hand off**. Only reading
and the handoff use the model; the rest is scripts. SKILL = this folder, RUN = the run folder.

## Requires: the claude-ai-connector skill

This skill depends on the **claude-ai-connector** skill (installed next to it, in
`~/.claude/skills/claude-ai-connector`). The connector builds one local MCP server ("bridge") per
claude.ai login, and each bridge keeps a `cache.sqlite` of that login's chats. Without it the
matrix misses every claude.ai chat. Before every run:

```bash
python -I SKILL/scripts/check_deps.py
```

It checks the connector skill is installed, each bridge in `config.json` is registered as an MCP
server, and each bridge's cache has chats (with the newest date). On any FAIL, run the
`claude-ai-connector` skill to install, repair or re-cookie that bridge, then check again.
collect.py also refuses to run when a bridge cache is missing (override only on the person's
say-so with `--allow-missing-claude-ai`, and say which chats the matrix will lack). A new person:
set up the connector first, then list each bridge in `config.json → claude_ai_bridges`.

Everything specific to one person lives in `config.json`: name, output folders, the claude.ai
bridges (server name and cache path for each login), extra skill folders, and the patterns that
flag platforms and personal-life conversations. On a new computer or for a new person, edit
config.json first; nothing else needs changing.
A new install has only `config.example.json`: copy it to `config.json` and fill it in
(config.json is per-person and never committed).

## 0. Scope and run folder

- **Scope `all`** (default): every source. RUN = `config.default_out_all/<YYYY-MM-DD>`. Use it for
  the person's own purposes: resume, interviews, job search.
- **Scope `work`**: leaves out conversations flagged personal. RUN =
  `config.default_out_work/<YYYY-MM-DD>`. Use it when an employer or manager will see the result.
- A **refresh** reuses an earlier RUN (step 7).

Ask only if the request doesn't settle it. "For my manager / leadership / job description" →
work. "For my resume / job search / everything" → all.

## 1. Sync claude.ai through the connector

The claude.ai side comes from the claude.ai connector's local caches (the `claude-ai-connector`
skill sets them up). Before collecting, call `sync_chats` on every bridge listed in
`config.claude_ai_bridges` (tool `mcp__<server>__sync_chats`; load with ToolSearch `+claude-ai`
if deferred). Each returns "Synced N of M changed chats; T indexed of U on claude.ai." Report T/U.

On 401/403 or a missing server, the cookie expired or the server isn't loaded: run the
`claude-ai-connector` skill to repair it, or continue with the existing cache and say how old it
is. Don't read chats one by one with `get_chat` to build the corpus; collect.py reads the whole
cache. Use `get_chat` only to check one chat while reading.

## 2. Collect and batch (scripts)

```bash
python -I SKILL/scripts/collect.py --out RUN --scope all
python -I SKILL/scripts/digest.py --run RUN
```

collect.py reads every `~/.claude/projects/*/*.jsonl` session (typed messages, messages sent
mid-turn, artifact comments, Claude's replies, tool calls, files written, skills run, MCP servers
used), each claude.ai cache, memory notes and installed skills → `RUN/corpus.jsonl` and
`RUN/collect_report.md`. digest.py merges continued sessions → `RUN/batches/batch_NNN.md` and
`batches/index.json`.

Other sources (a ChatGPT export, meeting transcripts, Slack or Teams messages, sent email,
calendar) come in through `collect.py --extra-sources <folder>`: a folder of `*.jsonl` files,
one conversation, thread, meeting or email thread per line, with at least `id`, `source`, `title`
and `user_turns` (what the owner wrote or said). The job-transition skill's importers write this
format; the shape is documented above `collect_extra()` in collect.py.

**Before reading, tell the person the counts** (collect_report.md) **and digest.py's estimate**
(batches, tokens), and confirm. A first full run over ~1,000 conversations is ~30-40 batches.
Ways to shrink it: `digest.py --sources claude-code,claude.ai` (skip memory and skills),
`collect.py --since YYYY-MM-DD`, `--skip-personal`.

## 3. Read the batches (model)

Read `SKILL/references/extraction.md` first, every run. Then, for each `todo` batch
(`add_evidence.py --run RUN --status` names the next):

1. `python -I SKILL/scripts/add_evidence.py --run RUN --vocab` to see names already in use.
2. Read the whole batch. Write atomic skill rows per extraction.md.
3. Save to `RUN/rows_NNN.json`, then
   `python -I SKILL/scripts/add_evidence.py --run RUN --file RUN/rows_NNN.json --batch batch_NNN.md`.
   NOT SAVED = fix and resend the whole file.

Subagents may read batches to keep this context small: **one at a time, two at most**; a wide
fan-out costs far more for no better result. Give each the RUN path, its batch names and the
extraction.md path; it reports only "batch, rows added". Check `--status` between. A run can stop
and resume at any batch.

## 4. Build the matrix (script)

```bash
python -I SKILL/scripts/build_matrix.py --run RUN [--title "<Name> capabilities matrix"]
```

Writes `matrix.xlsx` (Matrix, Capabilities, Platforms x Domains heat map, Timeline, Evidence),
`matrix.csv`, `matrix.md`, `matrix.json`, `job_search_handoff.json` and `site/index.html`. Levels
and recency are computed (rules in the script header); never hand-edit them. To change one, fix
or add evidence and rebuild.

Quality pass before handing over:
- Sort the Matrix sheet by conversations. Rename any skill that is just a platform name or a
  near-duplicate of another, in evidence.jsonl, and rebuild.
- Spot-check five Expert/Advanced rows against their example conversations.
- A domain the person clearly works in with no rows means a batch was skimmed: reread it.

## 5. Job-search handoff (model)

`job_search_handoff.json` lists every capability at Proficient or above, ranked by level and
recency, with platforms, top skills and proof. For each one, fill three fields (they survive
rebuilds):

- `search_phrases`: 2-4 phrases of 2-3 words naming the **outcome or activity**, not a title
  ("marketing automation", "conversion tracking", "CRM migration", "revenue operations"). These
  are what job boards get searched with.
- `titles`: 4-8 job titles the same work hides under, from narrow to broad ("Marketing
  Operations Manager", "HubSpot Administrator", "RevOps Manager", "GTM Engineer"...).
- `resume_bullets`: 1-3 proof lines in the person's voice, with a number or named system from the
  proof, no customer names.

Then tell the person the file path. The job-search skill's "Search by capability" step uses it:
capability phrases on both the local and remote axes, titles per capability, and proof lines for
tailoring. Never invent a capability or a number that isn't in the evidence.

## 6. Deliver

- Give full paths: RUN, matrix.xlsx, job_search_handoff.json. Report build_matrix's headline
  numbers (skills, domains, levels).
- **Publish the page** when someone else will see it or the person asks for an artifact: read the
  artifact server's `guide` (topic `pages`) once per session, then `publish_files` with
  `site/index.html` as `index.html`, the matrix title, icon `chart`. It starts private; only the
  person can share it.
- Before publishing, search matrix.json for customer names, emails and phone numbers and remove
  them from those rows' evidence.
- For an employer audience, publish a `work` scope run, not the `all` run (it can carry personal
  and job-search material).

## 7. Refresh later

```bash
python -I SKILL/scripts/collect.py --out RUN --scope <same>
python -I SKILL/scripts/digest.py --run RUN --refresh
```

Sync claude.ai first (step 1). `--refresh` keeps batches already read and batches only
conversations that are new or changed; read those (step 3), rebuild (step 4), and fill the
handoff fields for any new capability (step 5).

## Files

| File | What |
|---|---|
| `config.json` | the only per-person file: name, folders, bridges, patterns, digest sizes |
| `scripts/check_deps.py` | checks the claude-ai-connector dependency; run before every collect |
| `scripts/collect.py` | sources → corpus.jsonl; stops if a bridge cache is missing |
| `scripts/digest.py` | corpus → reading batches; `--refresh` for new/changed only |
| `scripts/add_evidence.py` | the only way rows enter evidence.jsonl; `--vocab`, `--status` |
| `scripts/build_matrix.py` | evidence → xlsx, csv, md, json, handoff, page |
| `references/extraction.md` | how to read a batch: granularity, fields, depth scale |
| `references/domains.json` | the allowed top-level domains |
| `references/page_template.html` | the artifact page template |
