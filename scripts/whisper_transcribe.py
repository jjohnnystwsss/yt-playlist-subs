#!/usr/bin/env python3
"""Transcribe caption-less audio with faster-whisper (config-driven).

Usage:  ./whisperenv/bin/python whisper_transcribe.py --config config.json
Every config field has a sensible default. Outputs whisper_out/<id>.srt / .txt and is
resumable (already-done files are skipped).

Beyond a plain transcribe loop it does three things that matter in practice:
  1. VAD fallback: if the VAD filter drops a very short clip to zero segments, it retries
     once with VAD off.
  2. Hallucination guard: on silent / music-only audio Whisper invents text (looping the
     same line, or spam like "please subscribe"). Such outputs are flagged "no narration"
     and not written as a real transcript.
  3. Config-driven: language / model / prompt / corrections come from config — no domain
     is hard-coded. Leave whisper_language empty to auto-detect.
"""
import sys, os, glob, time, re, json, argparse, collections


def load_config():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=os.environ.get("YTSUBS_CONFIG", "config.json"))
    # parse_known_args so importing this module (e.g. under pytest) doesn't choke on argv.
    args, _ = ap.parse_known_args()
    if os.path.exists(args.config):
        return json.load(open(args.config, encoding="utf-8"))
    return {}


CFG = load_config()
AUDIO = CFG.get("audio_dir", "audio")
OUT = CFG.get("whisper_out_dir", "whisper_out")
TITLES = CFG.get("titles_tsv", "titles.tsv")
LANG = CFG.get("whisper_language") or None            # None → auto-detect
MODEL = os.environ.get("WMODEL", CFG.get("whisper_model", "deepdml/faster-whisper-large-v3-turbo-ct2"))
PROMPT = CFG.get("initial_prompt") or None
CORR = CFG.get("corrections", {}) or {}
# Extra spam/hallucination phrases can be added per language via config.
DEFAULT_HALLU = [
    "please subscribe", "thanks for watching", "like and subscribe",
    "請不吝點贊", "訂閱", "轉發", "打賞", "字幕志愿者", "字幕志願者",
    "杨栋梁", "楊棟樑", "谢谢观看", "謝謝觀看", "明鏡與點點欄目",
]
HALLU = DEFAULT_HALLU + list(CFG.get("hallucination_phrases", []) or [])

# id -> title (log display only; missing titles.tsv is fine)
id2title = {}
if os.path.exists(TITLES):
    for line in open(TITLES, encoding="utf-8"):
        p = re.split(r"\\t|\t", line.strip())
        if len(p) >= 3:
            id2title[p[1]] = "\t".join(p[2:])


def fix(t):
    for a, b in CORR.items():
        t = t.replace(a, b)
    return t


def sec2ts(s):
    h = int(s // 3600); m = int((s % 3600) // 60); ss = s % 60
    return f"{h:02d}:{m:02d}:{int(ss):02d},{int((ss-int(ss))*1000):03d}"


def looks_hallucinated(lines):
    """Silent-audio hallucination: the same line looped, or a handful of spam phrases.
    Returns True if the transcript should be discarded as 'no narration'."""
    lines = [l for l in lines if l.strip()]
    if not lines:
        return True
    counts = collections.Counter(lines)
    top, n = counts.most_common(1)[0]
    if n >= max(4, 0.6 * len(lines)):           # one line dominates → looped hallucination
        return True
    if len(counts) <= 2 and len(lines) >= 6:    # only 1-2 distinct lines across many segments
        return True
    hit = sum(1 for l in lines if any(h in l for h in HALLU))
    if hit >= max(2, 0.5 * len(lines)):         # mostly spam phrases
        return True
    return False


def transcribe(model, path, use_vad):
    segments, info = model.transcribe(
        path, language=LANG, vad_filter=use_vad,
        vad_parameters=dict(min_silence_duration_ms=500) if use_vad else None,
        initial_prompt=PROMPT, beam_size=5, condition_on_previous_text=True)
    rows = [(seg.start, seg.end, fix(seg.text.strip())) for seg in segments]
    return rows, info


def main():
    # Imported here (not at module top) so helpers like looks_hallucinated stay importable
    # for tests without faster-whisper installed or a model download.
    from faster_whisper import WhisperModel
    print(f"[loading model] {MODEL} (int8, cpu) ...", flush=True)
    model = WhisperModel(MODEL, device="cpu", compute_type="int8", cpu_threads=8)
    print("[model ready]", flush=True)

    os.makedirs(OUT, exist_ok=True)
    files = sorted(set(
        glob.glob(f"{AUDIO}/*.m4a") + glob.glob(f"{AUDIO}/*.webm") + glob.glob(f"{AUDIO}/*.mp4")))
    print(f"[to transcribe] {len(files)} file(s)", flush=True)

    done = 0
    skipped_silent = []
    for f in files:
        vid = os.path.splitext(os.path.basename(f))[0]
        srt_p = f"{OUT}/{vid}.srt"; txt_p = f"{OUT}/{vid}.txt"
        if os.path.exists(srt_p) and os.path.getsize(srt_p) > 0:
            print(f"[skip done] {vid}", flush=True); done += 1; continue
        t0 = time.time()
        print(f"[start] {vid}  {id2title.get(vid,'')}", flush=True)

        rows, info = transcribe(model, f, use_vad=True)
        if not rows:                                    # VAD dropped a short clip to empty
            print(f"    [VAD emptied, retrying with VAD off] {vid}", flush=True)
            rows, info = transcribe(model, f, use_vad=False)

        text_lines = [r[2] for r in rows]
        if looks_hallucinated(text_lines):
            print(f"[flagged no-narration/hallucination, skipping] {vid}  (segments={len(rows)})", flush=True)
            skipped_silent.append(vid)
            open(f"{OUT}/{vid}.silent", "w").write("no narration / hallucination\n")
            done += 1
            continue

        srt = []
        for i, (st, en, line) in enumerate(rows, 1):
            srt.append(f"{i}\n{sec2ts(st)} --> {sec2ts(en)}\n{line}\n")
            if i % 40 == 0:
                print(f"    ...{vid} {i} segments ({en:.0f}s)", flush=True)
        open(srt_p, "w", encoding="utf-8").write("\n".join(srt))
        open(txt_p, "w", encoding="utf-8").write("\n".join(text_lines))
        done += 1
        print(f"[done] {vid}  segments={len(rows)}  audio={info.duration:.0f}s  "
              f"elapsed={time.time()-t0:.0f}s  progress {done}/{len(files)}", flush=True)

    print(f"[all done] {done}/{len(files)} file(s)"
          + (f"; {len(skipped_silent)} flagged no-narration: {', '.join(skipped_silent)}" if skipped_silent else ""),
          flush=True)


if __name__ == "__main__":
    main()
