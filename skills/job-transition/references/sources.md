<!--
  sources.md (job-transition)
  Author:  Jibril Sulaiman (with Claude Code)
  Date:    2026-12-03 (v1.0)
  What:    How to gather each evidence source in phase 1 and turn it into capabilities-matrix
           extra-source records. Read the section for each source config.json enables.
-->

# Phase 1 sources: what to gather and how

Every source ends up as `WS/sources/<source>.jsonl`, one record per conversation, thread,
meeting or email thread, in the capabilities-matrix extra-source format:

```json
{"id": "slack:C0123/2026-W47", "title": "#channel, week of Nov 17", "first": "2026-11-17", "last": "2026-11-23",
 "account": "Workspace name", "link": "https://...", "user_turns": [{"kind": "typed", "text": "what the person wrote"}]}
```

Keep **only what the person wrote or said**. Other people's messages are context, not evidence
of the person's skills, and they are other people's data. Script-backed sources write their file
directly; connector sources go through `scripts/add_source_records.py`, which validates, drops
repeats and strips secrets, emails and phone numbers. Gather in date windows, newest first, and
save after every window so a stopped gather resumes cleanly.

Budget: connector gathering costs tokens per page. Default to the last `months` in config.json
(12) and the person's own messages only. Tell the person the window before starting.

## Claude Code and claude.ai (no work here)

The capabilities-matrix skill reads these itself (sessions on disk, claude.ai through the
claude-ai-connector caches). Sync the bridges in phase 2.

## ChatGPT export (script)

1. The person exports: chatgpt.com > Settings > Data controls > Export data. The email link
   gives a zip; they unzip it anywhere and give the folder (it holds `conversations.json`, or
   `conversations-000.json` ... shards). Older exports can be added too; the newest copy of each
   chat wins.
2. `python -I SKILL/scripts/import_chatgpt.py --export "<folder>" --out WS/sources`
3. Writes `chatgpt.jsonl` with each chat's typed messages on its final branch and a chatgpt.com
   link. Edited-away retries, tool output and browsing results are dropped.

## Meeting transcripts: Granola, Otter, Google Meet/Gemini, Zoom, Whisper (script)

1. Gather the files into folders the person names in `sources.transcript_folders`:
   - **Granola**: with the Granola connector, page through `search_meetings` (attended_only,
     date windows) and save each meeting's transcript with `get_meeting_transcript` as
     `YYYY-MM-DD <title> [<id>].md` with the participants line at the top. Skip meetings that
     are personal or that the person says to leave out.
   - **Otter**: export each conversation as TXT or DOCX (Otter > conversation > Export).
   - **Google Meet / Gemini notes**: they are Google Docs in Drive ("Notes by Gemini"); with
     the Drive connector, export each as text, or the person downloads them as .docx.
   - **Zoom**: cloud recording transcripts download as .vtt.
   - **Recordings with no transcript**: transcribe locally (faster-whisper); never upload a
     work recording to a web transcription service without the person's OK.
2. `python -I SKILL/scripts/import_transcripts.py --folder "<folder>" --out WS/sources --owner "<name as labelled>" --owner Me`
3. Lines whose speaker label matches `--owner` become the person's turns. Unlabelled
   transcripts are kept in chunks and marked "unlabelled": the reader must judge who said what.
   If no label matches, open one file, read its speaker names, rerun with the right `--owner`.

## Slack (connector)

Tools: `slack_search_public_and_private` (or the workspace's Slack MCP).

1. For each month window, newest first: search `from:<@person's user id> after:YYYY-MM-01
   before:YYYY-MM-01` (find the id with `slack_search_users` or from one of their messages),
   20 per page, every page.
2. Group the person's messages by channel and ISO week: one record per channel-week.
   `id` = `<channel id>/<YYYY-Www>`, `title` = `#channel, week of <Monday>`, `user_turns` = each
   message as `{"kind": "typed", "text": ...}` (threads included), `link` = the first message's
   permalink.
3. Skip DMs that are personal, social chatter channels, and bot-only messages.
4. `add_source_records.py --out WS/sources --source slack --file <window>.json`

## Microsoft Teams (connector)

Same as Slack with the Teams connector's search: the person's own messages, one record per
chat or channel per week. Source name `teams`.

## Email (connector: Gmail or Outlook)

1. Search the person's **sent** mail by month window (`in:sent after:... before:...` in
   Gmail). Sent mail shows what they did; received mail mostly shows what others asked.
2. One record per thread: `title` = subject, `user_turns` = the person's own messages in the
   thread, first 1,500 characters each, quoted replies and signatures cut off.
3. Leave out: personal mail, HR/benefits/pay mail, legal, anything marked confidential, and
   mail with attachments the person shouldn't take (contracts, customer lists).
4. `add_source_records.py --source email --keep-email-domain <none by default>`

Received mail is worth one extra pass for **requests the person receives**: subjects and first
lines of mail sent to them that ask for something (tag `"kind": "request received"`). Those show
responsibilities others rely on them for.

## Calendar (connector)

Meetings show recurring responsibilities, who the person works with, and what they run.

1. List events by month window. Group recurring series into one record each.
2. `title` = series or event title, `user_turns` = one line per occurrence or series summary:
   `"Weekly, organizer, 6 attendees from 3 teams: sales sync"`, plus the event description's
   first 300 characters if the person wrote it (`kind: "meeting"`).
3. Skip personal events, holds, OOO and focus blocks.
4. `add_source_records.py --source calendar`

## After gathering

`python -I SKILL/scripts/add_source_records.py --out WS/sources --summary` lists counts and date
ranges per source; report them to the person, then phase 2.
