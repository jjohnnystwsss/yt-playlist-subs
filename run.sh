#!/usr/bin/env bash
# One-shot pipeline: playlist URL -> merged transcript markdown.
# Runs steps 0,2,3,4,6,7 of the workflow (see SKILL.md / README). The cookie step (1) and
# the members-only pass (5) are interactive and stay manual — see README "Cookies".
#
# Usage:
#   ./run.sh "<playlist_url>" [cookies.txt]
#
# Assumes ./ytenv (yt-dlp+curl_cffi) and, for caption-less videos, ./whisperenv
# (faster-whisper) exist. Run ./setup.sh first if not. Reads ./config.json for languages,
# Whisper prompt, corrections, etc. — copy references/config.example.json to config.json.
set -euo pipefail

URL="${1:?usage: ./run.sh \"<playlist_url>\" [cookies.txt]}"
COOK="${2:-}"
HERE="$(cd "$(dirname "$0")" && pwd)"
YTDLP="$HERE/ytenv/bin/yt-dlp"
[ -x "$YTDLP" ] || YTDLP="yt-dlp"   # fall back to system yt-dlp (impersonation may be unavailable)

CFG="config.json"; [ -f "$CFG" ] || CFG="$HERE/references/config.example.json"
jqget() { python3 -c "import json,sys;print(json.load(open('$CFG')).get('$1','$2'))"; }
SUB_LANGS="$(jqget sub_langs 'en.*')"

COOKARG=(); [ -n "$COOK" ] && COOKARG=(--cookies "$COOK")
mkdir -p subs audio whisper_out

echo "== (0) playlist titles =="
"$YTDLP" --flat-playlist "${COOKARG[@]}" \
  --print "%(playlist_index)03d\t%(id)s\t%(title)s" "$URL" > titles.tsv
echo "   $(wc -l < titles.tsv) videos"

echo "== (2) subtitles =="
"$YTDLP" --skip-download --write-subs --write-auto-subs --ignore-errors \
  --sub-langs "$SUB_LANGS" --sub-format "srt/vtt" --convert-subs srt \
  "${COOKARG[@]}" --impersonate chrome \
  --sleep-requests 1 --retries 8 --retry-sleep 12 \
  -o "subs/%(playlist_index)03d-%(id)s.%(ext)s" "$URL" 2>subs_err.log || true

echo "== (3) classify caption-less =="
# videos with no subtitle file written and not flagged members-only
: > nocap_urls.txt
while IFS= read -r line; do
  idx="$(printf '%s' "$line" | sed -E 's/\\t|\t/\t/g' | cut -f1)"
  id="$(printf '%s'  "$line" | sed -E 's/\\t|\t/\t/g' | cut -f2)"
  [ -z "$id" ] && continue
  if ! ls "subs/${idx}-${id}."*.srt >/dev/null 2>&1; then
    if grep -q "$id" subs_err.log && grep "$id" subs_err.log | grep -qi "Join this channel"; then
      echo "   [$idx] $id -> members-only (handle manually, see README)"
    else
      echo "https://youtu.be/$id" >> nocap_urls.txt
      echo "   [$idx] $id -> no captions (queued for Whisper)"
    fi
  fi
done < titles.tsv

if [ -s nocap_urls.txt ]; then
  echo "== (4) download audio for caption-less =="
  "$YTDLP" -f "bestaudio[ext=m4a]/bestaudio" --ignore-errors \
    "${COOKARG[@]}" --impersonate chrome --sleep-requests 1 --retries 8 \
    -o "audio/%(id)s.%(ext)s" -a nocap_urls.txt 2>audio_err.log || true

  if [ -x "$HERE/whisperenv/bin/python" ]; then
    echo "== (6) Whisper transcription =="
    "$HERE/whisperenv/bin/python" "$HERE/scripts/whisper_transcribe.py" --config "$CFG"
  else
    echo "   [skip] whisperenv not found — run ./setup.sh to enable Whisper for caption-less videos."
  fi
fi

echo "== (7) assemble =="
python3 "$HERE/scripts/assemble.py" --config "$CFG"
echo "Done."
