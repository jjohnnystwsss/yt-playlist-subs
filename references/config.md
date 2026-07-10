# config.json reference

Copy `references/config.example.json` (generic) or `references/config.zh-example.json`
(Traditional-Chinese lectures) to `config.json` in your working folder, then edit.
Both `whisper_transcribe.py` and `assemble.py` read it (`--config config.json` or the
`YTSUBS_CONFIG` env var). Every field has a default; scripts are resumable, so you can
leave fields blank, run once, inspect, then refine and re-run.

| Field | Default | Purpose |
|---|---|---|
| `sub_langs` | `"en.*"` | Passed to yt-dlp `--sub-langs`. Use a **loose** matcher to grab every track for a language in one pass, e.g. `"zh-Hant.*,zh-TW"` or `"en.*"`. Selection happens later. |
| `priority` | `[]` | Optional per-episode track order (put manual codes first). If empty, a language-neutral heuristic prefers original tracks over machine-translated ones. |
| `manual_langs` | `[]` (or `priority[0]`) | Codes to badge as "manual" in the output. Cosmetic only. |
| `whisper_language` | `null` | Language for Whisper. `null` = auto-detect. Set e.g. `"zh"`, `"en"` if you know it (faster, more accurate). |
| `whisper_model` | `deepdml/faster-whisper-large-v3-turbo-ct2` | Any faster-whisper model id. Turbo is a good speed/quality default on CPU. |
| `initial_prompt` | `""` | Seed Whisper with domain jargon (names, terms, brands) to cut homophone errors dramatically. |
| `corrections` | `{}` | `{"misheard": "correct"}` — batch fixes systematic mishearings in both subs and Whisper output. |
| `hallucination_phrases` | `[]` | Extra spam/hallucination phrases to detect on silent audio, added to the built-in list. |
| `title` / `channel` | — | Heading + subtitle for the assembled markdown. |
| `dest` | `"."` | Output folder for the markdown + cleaned Whisper srt copies. |
| `titles_tsv`, `subs_dir`, `member_subs_dir`, `audio_dir`, `whisper_out_dir` | `titles.tsv`, `subs`, `member_subs`, `audio`, `whisper_out` | Working paths — usually leave as-is. |

## How track selection works

For each episode, `assemble.py` picks one source:
**public official subs > member official subs > Whisper**. Within a source, if multiple
language tracks exist it calls `pick_lang`:

1. If any code in `priority` is present, take the earliest-listed one.
2. Otherwise prefer **non-machine-translated** tracks. yt-dlp names auto-translations like
   `en-zh-Hant` (target + source), giving them 3+ hyphen segments; originals like `en` or
   `zh-Hant` have 1–2. The heuristic drops the translated ones and picks the shortest
   original code. This works for any language without configuration.
