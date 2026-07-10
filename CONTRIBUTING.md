# Contributing

Thanks for your interest! This project turns a YouTube playlist into merged transcripts,
handling four caption situations (manual subs / auto subs / no captions → Whisper /
members-only → cookie).

## Development setup

```bash
git clone https://github.com/<you>/yt-playlist-subs
cd yt-playlist-subs
python3 -m pip install pytest
python3 -m pytest -q tests/      # pure-logic tests, no yt-dlp / faster-whisper needed
```

For an end-to-end run you also need the two venvs:

```bash
./setup.sh                       # creates ytenv + whisperenv
```

## What tests cover

`tests/` exercises the deterministic core:
- `parse_srt` — tag stripping, HTML unescape, overlap/duplicate collapsing
- `pick_lang` / `looks_machine_translated` — track selection, including the
  language-neutral heuristic that avoids machine-translated tracks with no config
- `looks_hallucinated` — the silent-audio hallucination guard

Please keep these green and add a test when you change parsing or selection logic.
The network-touching parts (yt-dlp, model inference) are intentionally not unit-tested;
verify those manually on a real playlist.

## Good first contributions

- Cross-platform cookie helper notes (Linux/Windows Chrome/Firefox).
- Additional default `hallucination_phrases` for more languages.
- A `--player-client` / rate-limit tuning guide as YouTube changes behaviour.
- Optional GPU (`device=cuda`) path in `whisper_transcribe.py`.

## Ground rules

- Keep the scripts importable without side effects (config/model loading stays inside
  `main()` / functions) so tests can import them.
- Never commit cookies, audio, or generated transcripts — `.gitignore` already blocks them.
- Respect YouTube's Terms of Service and creators' rights; this tool is for personal use,
  research, accessibility, and content you have the right to access.
