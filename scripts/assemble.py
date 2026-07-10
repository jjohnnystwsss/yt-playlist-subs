#!/usr/bin/env python3
"""Assemble multi-source subtitles/transcripts into one markdown file (config-driven).

Usage:  python3 assemble.py --config config.json

Per episode, picks ONE source by priority:
  public official subs (subs/) > member official subs (member_subs/) > Whisper (whisper_out/).
When an episode has multiple language tracks, picks the best one (see pick_lang):
manual/original tracks are preferred over machine-translated tracks — this works for ANY
language, not just the ones listed in config.priority.

It parses the chosen .srt (strips indices / timestamps / tags / overlapping lines),
applies the `corrections` dictionary, sorts by episode number, writes one markdown with
source badges, and lists anything still missing. Output goes to config.dest.
"""
import os, re, glob, html, json, argparse


def load_config():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.environ.get("YTSUBS_CONFIG", "config.json"))
    # parse_known_args (not parse_args) so importing this module under pytest/other argv
    # doesn't crash on unrelated flags.
    args, _ = ap.parse_known_args()
    return json.load(open(args.config, encoding="utf-8")) if os.path.exists(args.config) else {}


CFG = load_config()
SUBS = CFG.get("subs_dir", "subs")
MEMSUBS = CFG.get("member_subs_dir", "member_subs")
WOUT = CFG.get("whisper_out_dir", "whisper_out")
TITLES = CFG.get("titles_tsv", "titles.tsv")
# priority is OPTIONAL now — an empty list still works thanks to the language-neutral heuristic.
PRIORITY = CFG.get("priority", [])
CORR = CFG.get("corrections", {}) or {}
TITLE = CFG.get("title", "YouTube Playlist — Transcripts")
CHANNEL = CFG.get("channel", "")
DEST = CFG.get("dest", ".")
# Codes treated as "manual" for the badge label. Defaults to priority[0] if given.
MANUAL_LANGS = set(CFG.get("manual_langs", [PRIORITY[0]] if PRIORITY else []))


def fix(t):
    for a, b in CORR.items():
        t = t.replace(a, b)
    return t


# ---- title map (parsed lazily so the module stays importable without titles.tsv) ----
idx2title, idx2id = {}, {}


def load_titles(path=TITLES):
    idx2title.clear(); idx2id.clear()
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        p = re.split(r"\\t|\t", line.rstrip("\n"))
        if len(p) >= 3:
            idx2title[p[0]] = "\t".join(p[2:])
            idx2id[p[0]] = p[1]


def parse_srt(path):
    raw = open(path, encoding="utf-8").read()
    lines = []
    for block in re.split(r"\n\s*\n", raw):
        txt = []
        for ln in block.splitlines():
            ln = ln.strip()
            if not ln or ln.isdigit():
                continue
            if re.match(r"^\d\d:\d\d:\d\d[,.]\d+ -->", ln):
                continue
            ln = html.unescape(re.sub(r"<[^>]+>", "", ln)).strip()
            if ln:
                txt.append(ln)
        if txt:
            lines.append(" ".join(txt))
    out = []
    for ln in lines:
        ln = fix(ln)
        if out and (ln == out[-1] or ln in out[-1]):     # exact dup / contained in previous
            continue
        if out and out[-1] in ln:                          # previous is a prefix → keep the longer
            out[-1] = ln
            continue
        out.append(ln)
    return "\n".join(out)


def looks_machine_translated(code):
    """yt-dlp auto-translation tracks look like 'en-zh-Hant' or 'zh-Hant-zh-TW' — i.e. a
    target lang followed by a SOURCE lang segment. Original manual/ASR tracks are plain
    ('en', 'zh-Hant', 'pt-BR'). Heuristic: a translated code embeds a second language tag,
    so it has more segments than the base. This is language-agnostic."""
    segs = code.split("-")
    # Base BCP-47 is lang or lang-REGION/lang-Script (1-2 segments). 3+ segments almost
    # always means a "<target>-<source...>" auto-translation.
    return len(segs) >= 3


def pick_lang(files):
    """files: {lang_code: path}. Choose the best track.
    1) Honour config.priority order if any listed code is present.
    2) Otherwise prefer NON-machine-translated (original) tracks, shorter code first.
    Returns (lang, path) or (None, None)."""
    for lang in PRIORITY:
        if lang in files:
            return lang, files[lang]
    if files:
        ranked = sorted(files, key=lambda c: (looks_machine_translated(c), len(c.split("-")), c))
        k = ranked[0]
        return k, files[k]
    return None, None


def srt_by_prefix(dirpath, prefix):
    """Collect <prefix>.<lang>.srt and <prefix>-*.<lang>.srt tracks. prefix = idx or video id."""
    files = {}
    for p in glob.glob(f"{dirpath}/{prefix}.*.srt") + glob.glob(f"{dirpath}/{prefix}-*.srt"):
        base = os.path.basename(p)[:-4]  # drop .srt
        m = re.search(r"\.([A-Za-z][\w-]*)$", base)
        lang = m.group(1) if m else base
        files[lang] = p
    return pick_lang(files)


def main():
    load_titles()
    # ---- decide a source per episode ----
    official, memsub, whisper, missing = [], [], [], []
    for idx in sorted(idx2title, key=lambda x: int(x) if x.isdigit() else x):
        vid = idx2id[idx]
        lang, p = srt_by_prefix(SUBS, idx)                 # subs/<idx>-<id>.<lang>.srt
        if p:
            official.append((idx, lang, p)); continue
        lang, p = srt_by_prefix(MEMSUBS, vid)              # member_subs/<id>.<lang>.srt
        if p:
            memsub.append((idx, lang, p)); continue
        wp = f"{WOUT}/{vid}.srt"
        if os.path.exists(wp) and os.path.getsize(wp) > 0:
            whisper.append((idx, wp)); continue
        missing.append(idx)                                # no narration / member w/o cookie / unprocessed

    # ---- build the document ----
    have = len(official) + len(memsub) + len(whisper)
    total = len(idx2title)
    md = [f"# {TITLE}\n"]
    if CHANNEL:
        md.append(f"> Channel / speaker: {CHANNEL} · {total} episodes\n")
    md.append(f"> **{have} / {total} episodes transcribed** = public official {len(official)} + "
              f"member official {len(memsub)} + Whisper {len(whisper)}"
              + (f"; {len(missing)} still unavailable.\n" if missing else ". **All captured!**\n"))
    md.append("> ⚙️ Items tagged \"Whisper\" are local speech-to-text; domain terms are batch-corrected "
              "but a few errors may remain — defer to the original video for exact wording.\n\n---\n")

    srcmap = {}
    for idx, lang, p in official: srcmap[idx] = ("official", lang, p)
    for idx, lang, p in memsub:   srcmap[idx] = ("memsub", lang, p)
    for idx, p in whisper:        srcmap[idx] = ("whisper", None, p)

    for idx in sorted(srcmap, key=lambda x: int(x) if x.isdigit() else x):
        kind, lang, p = srcmap[idx]
        title = idx2title[idx]; vid = idx2id[idx]
        if kind == "official":
            tag = "manual" if lang in MANUAL_LANGS else ("auto" if not looks_machine_translated(lang) else "translated")
            badge = f"`https://youtu.be/{vid}` · official {tag} subs ({lang})"
        elif kind == "memsub":
            tag = "manual" if lang in MANUAL_LANGS else ("auto" if not looks_machine_translated(lang) else "translated")
            badge = f"`https://youtu.be/{vid}` · 🔑 member official {tag} subs ({lang})"
        else:
            badge = f"`https://youtu.be/{vid}` · ⚙️ Whisper transcription"
        num = int(idx) if idx.isdigit() else idx
        md.append(f"\n## {num}. {title}\n")
        md.append(badge + "\n\n")
        md.append(parse_srt(p) + "\n")

    if missing:
        md.append("\n---\n\n## Still unavailable (no narration / member without cookie / unprocessed)\n")
        for idx in sorted(missing, key=lambda x: int(x) if x.isdigit() else x):
            num = int(idx) if idx.isdigit() else idx
            md.append(f"- Ep {num}: {idx2title[idx]}  `https://youtu.be/{idx2id[idx]}`")

    os.makedirs(DEST, exist_ok=True)
    out = "\n".join(md)
    safe_title = re.sub(r"[\\/:*?\"<>|]", "_", TITLE.split(" —")[0].strip()) or "transcripts"
    out_path = os.path.join(DEST, f"{safe_title}_transcripts.md")
    open(out_path, "w", encoding="utf-8").write(out)

    # keep cleaned Whisper srt copies for proofreading against timestamps
    if whisper:
        wdir = os.path.join(DEST, "whisper_srt"); os.makedirs(wdir, exist_ok=True)
        for idx, p in whisper:
            raw = fix(open(p, encoding="utf-8").read())
            num = int(idx) if idx.isdigit() else idx
            name = f"{num:03d}-{idx2id[idx]}.srt" if isinstance(num, int) else f"{num}-{idx2id[idx]}.srt"
            open(os.path.join(wdir, name), "w", encoding="utf-8").write(raw)

    print(f"public official: {len(official)}  member official: {len(memsub)}  "
          f"Whisper: {len(whisper)}  missing: {len(missing)}")
    print(f"transcribed: {have} / {total}")
    print(f"chars: {len(out)}")
    print(f"saved -> {out_path}")


if __name__ == "__main__":
    main()
