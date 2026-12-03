<!--
  extraction.md
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.0)
  What:    How to read a batch of conversation digests and turn it into evidence rows for the
           capabilities matrix. Read this before the first batch of every run, and give it to any
           subagent that reads batches.
-->

# Reading a batch: from conversations to atomic capabilities

Each batch file holds 15 to 40 conversation digests. For each digest, decide what the **owner**
(the person the matrix is for) showed they can do, and write one evidence row per atomic skill.

## 1. What counts as evidence

Count a skill when the conversation shows the owner **doing, directing or deciding** something:
asking Claude to build X and then iterating on it, specifying how a system should work,
diagnosing why numbers disagree, writing an SOP, briefing a teammate, correcting Claude with
domain knowledge, shipping a page.

Don't count:
- Things Claude did that the owner only received without steering (a one-line "fix this" with no
  follow-up is depth 1-2 at most).
- Pure lookups ("what is X?") unless they lead into applied work. A lookup alone is depth 1.
- Personal-life tasks (health, car buying, politics, family). Skip them, or tag the domain
  `Personal and other` if the reading shows a real transferable skill (e.g. negotiation strategy).
- Claude's own generic advice the owner never acted on.

Corrections the owner gives Claude are strong evidence: they show the owner knew the domain
better than the first draft (e.g. "that's the invoice amount, not spend").

## 2. Granularity: atomic skills

An atomic skill is **verb + specific object + platform or context**, narrow enough that a hiring
manager could ask "show me" and one conversation could prove it.

| Too broad | Atomic |
|---|---|
| HubSpot | Build HubSpot custom objects with associations to contacts for event registrations |
| HubSpot workflows | Write Node custom code actions in HubSpot workflows that call external APIs |
| Meta ads | Set up Meta Conversions API (server-side Purchase events) from HubSpot workflows |
| Attribution | Capture first- and last-touch UTMs on form submissions into a custom object |
| Reporting | Reconcile Meta-reported leads against CRM registrations to find over-counting |
| Stripe | Configure Stripe payment links with subscription trials that start after a one-time charge |
| Documentation | Write click-by-click build SOPs from screen recordings and chat history |
| AI | Build Claude Code skills with scripts, references and validation gates |

One conversation usually yields 2 to 8 atomic skills. A long build session can yield 15+. Don't
pad: if a conversation only touched one thing, write one row.

**Reuse names.** Before a batch, run `add_evidence.py --vocab` (or `--vocab --domain "<domain>"`)
and reuse an existing skill name whenever it means the same thing. A new name is right only when
the skill is genuinely different. Capability names group 3-15 skills (e.g. "Workflow custom code",
"Server-side conversion tracking", "Payment link and checkout setup").

## 3. Fields

```json
{
  "conv_id": "code:0f3a... | chat:9b1e... | memory:... | skill:...",
  "domain": "one name from references/domains.json, exactly",
  "capability": "mid-level group, Title case, reused across rows",
  "skill": "atomic skill: verb + object + platform/context",
  "action": "designed|built|configured|automated|integrated|migrated|debugged|analyzed|reconciled|reported|documented|wrote|trained|advised|managed|researched|tested|reviewed|negotiated|presented",
  "depth": 3,
  "role": "owner|co-builder|directed|reviewer|learner",
  "outcome": "shipped|in_progress|handed_off|abandoned|advice_only|unknown",
  "platforms": ["HubSpot", "Stripe"],
  "artifact": "what was produced, short: 'Ticket Purchases custom object + sync workflow'",
  "evidence": "one or two sentences in plain words: what the owner did or decided, with a number or name if the digest has one"
}
```

- **depth** (1-5):
  1. Asked about it or learned it; no applied result.
  2. Applied it with step-by-step guidance; a small change.
  3. Built or ran it and it worked in real use.
  4. Designed a multi-part system, or solved a hard, non-obvious problem (root cause, edge cases).
  5. Set the standard others follow: architecture across systems, a reusable skill/SOP, taught a
     teammate, or overruled a wrong approach with evidence.
- **role**: `owner` did or decided it; `co-builder` built it with a teammate; `directed` specified it
  and someone else built it (e.g. "Sam built it from my doc"); `reviewer` checked someone else's
  work; `learner` was being taught.
- **outcome**: `shipped` only when the digest shows it went live or was used (published page,
  workflow on, report sent, "it works"). If unsure, `unknown`.
- **platforms**: use the names in config.json `platforms` where they fit; add a specific product
  name when needed (e.g. "Granola", "Obvio"). Leave the list empty when no system was involved
  (copywriting, strategy, hiring); never invent one to fill the field.
- **evidence**: paraphrase. Don't paste customer names, emails, phone numbers, keys or amounts
  tied to a named customer. Business totals (spend, counts) are fine.

Memory notes and skill descriptions (`memory:` and `skill:` ids) are supporting evidence: they
record what was built and learned. Give them rows too (a skill description is usually depth 4-5,
outcome `shipped`, action `built` or `documented`).

## 4. Writing rows

Write all rows for the batch into one JSON file in the run folder (e.g. `rows_007.json`), then:

```bash
python -I <skill>/scripts/add_evidence.py --run <run> --file <run>/rows_007.json --batch batch_007.md
```

If it says NOT SAVED, fix the listed rows and resend the whole file (nothing from that file was
saved). Read the warnings: rename near-duplicates to the existing name and resend only if the
names truly mean the same thing.

## 5. When a subagent reads batches

Give it: the run folder, the batch file names (one or two), this file's path, and the
instruction to run `--vocab` first and `add_evidence.py --batch` last. It reports back only:
batch names, rows added, and any batch it could not finish. Run reading subagents one at a time
(at most two at once); a wide fan-out burns tokens for no better result.
