"""
import_transcripts.py
Author:  Jibril Sulaiman (with Claude Code)
Date:    2026-12-03 (ET)
Deploy:  Part of the job-transition skill (scripts/import_transcripts.py). Run with Python 3:
           python -I import_transcripts.py --folder "<transcripts folder>" --out <workspace>/sources
                    [--owner "Alex" --owner "Me" --owner "Microphone"] [--source-name transcript]
What:    Reads meeting and recording transcripts from a folder (recursively): Granola exports,
         Otter .txt/.docx/.srt, Google Meet / Gemini notes saved as .docx or .txt, Zoom .vtt,
         Whisper .md/.txt. Writes <out>/<source-name>.jsonl in the capabilities-matrix extra-source
         format: one record per meeting with the lines the person said (when speakers are labelled
         and one of the --owner names matches), otherwise the meeting's notes and transcript cut
         into chunks and marked "unlabelled".
Why:     A lot of real work (decisions, specs, training others, vendor calls) only exists in
         meetings. The capabilities matrix needs it, and transcripts are where proof lives.

Recordings that look personal (interviews for other jobs, family, purchases) are kept but get
flagged by the capabilities-matrix personal patterns; nothing here is uploaded anywhere.
"""
import argparse, hashlib, json, os, re, sys, zipfile
from datetime import datetime, timezone

EXTS = (".md", ".txt", ".vtt", ".srt", ".docx")
SPEAKER = re.compile(r"^\s*(?:\[?\(?\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\)?\]?\s*)?"
                     r"(?:\*\*)?([A-Z][\w .'\-()]{0,40}?)(?:\*\*)?\s*[:\-]\s+(.+)$")
DATE_IN_NAME = re.compile(r"(20\d{2})[-_ ]?(\d{2})[-_ ]?(\d{2})")


def read_docx(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", errors="ignore")
    xml = re.sub(r"</w:p>", "\n", xml)
    return re.sub(r"<[^>]+>", "", xml)


def read_text(path):
    if path.lower().endswith(".docx"):
        return read_docx(path)
    txt = open(path, encoding="utf-8", errors="ignore").read()
    if path.lower().endswith((".vtt", ".srt")):
        lines = []
        for line in txt.splitlines():
            if not line.strip() or "-->" in line or line.strip().isdigit() or line.startswith("WEBVTT"):
                continue
            lines.append(re.sub(r"<v ([^>]+)>", r"\1: ", line).replace("</v>", ""))
        txt = "\n".join(lines)
    return txt


def file_date(path, text):
    m = DATE_IN_NAME.search(os.path.basename(path)) or DATE_IN_NAME.search(text[:500])
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}T00:00:00"
    return datetime.fromtimestamp(os.path.getmtime(path), timezone.utc).isoformat()[:19]


def title_of(path, text):
    m = re.search(r"^#\s+(.+)$", text, re.M)
    return (m.group(1).strip() if m else os.path.splitext(os.path.basename(path))[0])[:150]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", action="append", required=True, help="transcripts folder; repeatable")
    ap.add_argument("--out", required=True)
    ap.add_argument("--owner", action="append", default=[],
                    help="speaker label(s) that mean the person (name, 'Me', 'Microphone'); repeatable")
    ap.add_argument("--source-name", default="transcript")
    ap.add_argument("--account", default="")
    ap.add_argument("--chunk", type=int, default=600, help="chars per chunk for unlabelled transcripts")
    ap.add_argument("--max-chunks", type=int, default=25)
    ap.add_argument("--skip", action="append", default=[], help="skip files whose path contains this text")
    args = ap.parse_args()
    owners = [o.lower() for o in args.owner]
    os.makedirs(args.out, exist_ok=True)
    out_path = os.path.join(args.out, f"{args.source_name}.jsonl")
    seen_hash = set()
    n, labelled, dupes = 0, 0, 0
    with open(out_path, "w", encoding="utf-8") as out:
        for folder in args.folder:
            for root, _, files in os.walk(folder):
                for fn in sorted(files):
                    p = os.path.join(root, fn)
                    if not fn.lower().endswith(EXTS) or any(s.lower() in p.lower() for s in args.skip):
                        continue
                    if fn.upper().startswith(("INDEX", "ALL_", "README")):
                        continue
                    try:
                        text = read_text(p)
                    except Exception as e:
                        print(f"WARN: could not read {p}: {e.__class__.__name__}")
                        continue
                    if len(text.strip()) < 200:
                        continue
                    h = hashlib.sha1(re.sub(r"\s+", " ", text[:5000]).encode("utf-8", "ignore")).hexdigest()
                    if h in seen_hash:
                        dupes += 1
                        continue
                    seen_hash.add(h)
                    owner_lines = []
                    if owners:
                        for line in text.splitlines():
                            m = SPEAKER.match(line)
                            if m and any(o == m.group(1).strip().lower() or o in m.group(1).strip().lower() for o in owners):
                                owner_lines.append(m.group(2).strip())
                    if len(owner_lines) >= 3:
                        labelled += 1
                        turns, cur = [], ""
                        for l in owner_lines:
                            if len(cur) + len(l) > args.chunk and cur:
                                turns.append({"kind": "said", "text": cur})
                                cur = ""
                            cur += (" " if cur else "") + l
                        if cur:
                            turns.append({"kind": "said", "text": cur})
                    else:
                        flat = re.sub(r"\s+", " ", text)
                        turns = [{"kind": "unlabelled", "text": flat[i:i + args.chunk]}
                                 for i in range(0, len(flat), args.chunk)]
                    turns = turns[: args.max_chunks]
                    d = file_date(p, text)
                    rec = {"id": f"{args.source_name}:{hashlib.sha1(p.encode('utf-8')).hexdigest()[:16]}",
                           "source": args.source_name, "account": args.account or os.path.basename(folder),
                           "title": title_of(p, text), "first": d, "last": d,
                           "user_turns": turns, "link": p}
                    out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    n += 1
    print(f"Wrote {n} transcripts to {out_path} ({labelled} with the person's own lines found by speaker label, "
          f"{n - labelled} unlabelled; {dupes} duplicate files skipped).")
    if owners and labelled == 0 and n:
        print("No speaker label matched --owner. Check one file's speaker names and rerun with the right --owner values.")


if __name__ == "__main__":
    main()
