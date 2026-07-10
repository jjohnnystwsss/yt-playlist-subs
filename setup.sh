#!/usr/bin/env bash
# Create the two virtualenvs this tool needs and verify browser impersonation.
#   ytenv      — yt-dlp + curl_cffi (subtitle/audio fetch, dodges YouTube 429)
#   whisperenv — faster-whisper on Python 3.11 (local transcription of caption-less videos)
#
# Usage: ./setup.sh            (both venvs)
#        ./setup.sh --no-whisper   (skip whisperenv if you only need subtitles)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

echo "== ytenv (yt-dlp + curl_cffi) =="
python3 -m venv ytenv
./ytenv/bin/pip install -q --upgrade pip
./ytenv/bin/pip install -q -r requirements.txt
echo -n "   impersonation targets with Chrome: "
if ./ytenv/bin/yt-dlp --list-impersonate-targets 2>/dev/null | grep -qi chrome; then
  echo "OK"
else
  echo "MISSING — curl_cffi may not have installed correctly."
fi

if [ "${1:-}" != "--no-whisper" ]; then
  echo "== whisperenv (faster-whisper, Python 3.11) =="
  if command -v python3.11 >/dev/null 2>&1; then
    PY=python3.11
  else
    echo "   python3.11 not found. Install it (macOS: brew install python@3.11;"
    echo "   Debian/Ubuntu: sudo apt install python3.11-venv) then re-run, or use --no-whisper."
    exit 1
  fi
  "$PY" -m venv whisperenv
  ./whisperenv/bin/pip install -q --upgrade pip
  ./whisperenv/bin/pip install -q "faster-whisper>=1.0.0"
  echo "   whisperenv ready (model downloads on first transcription, ~1.6GB, then cached)."
fi

echo "== done =="
echo "Next: cp references/config.example.json config.json  (edit languages/prompt/corrections),"
echo "      then ./run.sh \"<playlist_url>\" [cookies.txt]"
