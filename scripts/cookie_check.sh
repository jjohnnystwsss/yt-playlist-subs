#!/usr/bin/env bash
# Preflight: is this cookie file valid, and can it reach a given (member) video?
# Run BEFORE a big batch so you fail fast with a clear message instead of mid-run.
#
# Usage:
#   scripts/cookie_check.sh <cookies.txt> <video_url_or_id> [yt-dlp-binary]
# Example:
#   scripts/cookie_check.sh ~/Desktop/www.youtube.com_cookies.txt https://youtu.be/XXXX ./ytenv/bin/yt-dlp
#
# Interpreting the result:
#   "Downloading subtitles" / "no subtitles"  -> cookie WORKS (grab subs, else use Whisper)
#   "Join this channel"                        -> cookie invalid OR account is not a member
#
# Note: a "cookies no longer valid / rotated" WARNING is often soft — the real test is
# whether the video below is reachable, so trust this probe over that warning.
set -euo pipefail

COOK="${1:?usage: cookie_check.sh <cookies.txt> <video_url_or_id> [yt-dlp-binary]}"
VIDEO="${2:?provide a video URL or id (ideally a members-only one)}"
YTDLP="${3:-yt-dlp}"

case "$VIDEO" in
  http*) URL="$VIDEO" ;;
  *)     URL="https://youtu.be/$VIDEO" ;;
esac

echo "[cookie_check] probing $URL"
OUT="$("$YTDLP" --skip-download --write-subs --write-auto-subs --sub-langs "all" \
        --cookies "$COOK" --impersonate chrome --retries 2 \
        -o "/tmp/ytsubs_probe.%(ext)s" "$URL" 2>&1 || true)"
rm -f /tmp/ytsubs_probe.* 2>/dev/null || true

if echo "$OUT" | grep -qi "Join this channel"; then
  echo "❌ cookie INVALID or account is NOT a member of this channel."
  echo "   Re-export a fresh cookie (incognito window, export, THEN close it) and retry."
  exit 1
elif echo "$OUT" | grep -qiE "Downloading subtitles|no subtitles|Downloading 1 format"; then
  echo "✅ cookie WORKS — video is reachable."
  echo "$OUT" | grep -iE "Downloading subtitles|no subtitles" | head -1
  exit 0
else
  echo "⚠️  inconclusive — raw yt-dlp tail:"
  echo "$OUT" | tail -5
  exit 2
fi
