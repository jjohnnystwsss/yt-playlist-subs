# yt-playlist-subs

[![CI](https://github.com/jjohnnystwsss/yt-playlist-subs/actions/workflows/ci.yml/badge.svg)](https://github.com/jjohnnystwsss/yt-playlist-subs/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Turn **any YouTube playlist** into one clean, merged transcript — handling every caption
situation automatically:

| Situation | How it's handled |
|---|---|
| ✍️ Creator's **manual** subtitles | Fetched directly (highest quality, preferred) |
| 🤖 **Auto / machine-translated** subtitles | Grabs the original-language track, **skips** the noisy machine-translated ones |
| 🎤 **No captions** | Downloads audio and transcribes locally with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) |
| 🔑 **Members-only** videos | Uses an exported member cookie, then the same logic |

Output is a single markdown file, ordered by episode, with a source badge on each entry
(see [`examples/sample_output.md`](examples/sample_output.md)).

It's also a [**Claude Code / Claude skill**](#use-as-a-claude-skill): drop it in your
skills folder and just say *"grab the transcripts for this playlist."*

> ⚠️ For personal use, research, and accessibility. Respect YouTube's Terms of Service and
> creators' rights — only fetch content you're allowed to access.

*(繁體中文說明在[下方](#中文說明)。)*

---

## Why this exists

Naively pointing `yt-dlp` at a playlist's subtitles gets you throttled (HTTP 429 on the
`timedtext` endpoint), misses members-only videos, and leaves caption-less videos empty.
This project packages the workflow that actually works end-to-end: browser impersonation +
cookies to beat rate limits, a language-neutral rule to avoid machine-translation noise,
local Whisper for the gaps, and a hallucination guard for silent clips.

## Requirements

- Python 3.11 (for Whisper; other steps work on 3.11–3.13)
- [`deno`](https://deno.com/) on PATH (yt-dlp uses it to solve YouTube's JS challenges) —
  Homebrew's `yt-dlp` bundles it; otherwise install separately
- ~1.6 GB disk for the Whisper model (downloaded once, cached)

## Quickstart

```bash
git clone https://github.com/jjohnnystwsss/yt-playlist-subs
cd yt-playlist-subs

./setup.sh                                   # creates ytenv + whisperenv, checks impersonation
cp references/config.example.json config.json  # edit languages / prompt / corrections

./run.sh "https://www.youtube.com/playlist?list=XXXX" [cookies.txt]
```

`run.sh` runs the whole pipeline: fetch titles → subtitles → classify → download audio for
caption-less videos → Whisper → assemble. The result is `*_transcripts.md` in your output
folder. Members-only videos are flagged for the manual member-cookie pass (below).

Prefer to run steps by hand or understand each one? See [`SKILL.md`](SKILL.md) for the full
seven-step workflow with copy-paste commands.

## Cookies (the part everyone trips on)

**Public videos** just need browser impersonation; a logged-in cookie helps avoid 429s.
On macOS, exporting Chrome's cookie once may pop a Keychain prompt — allow it, then reuse
the exported `cookies.txt`.

**Members-only videos** need a valid member cookie, and `--cookies-from-browser` doesn't
work (YouTube rotates the auth cookie). The reliable way:

1. Install the **"Get cookies.txt LOCALLY"** Chrome extension.
2. Open an **incognito window**, log in to YouTube (an account that's a paying member).
3. Open a members-only video, confirm it plays.
4. Export with the extension **without closing the tab**.
5. Save as `cookies.txt`, **then close the incognito window** (closing it before export
   lets YouTube rotate the cookie you just saved).

Two counter-intuitive things worth knowing:

- A `cookies no longer valid / rotated` **warning is often soft** — content still downloads.
  Trust a real probe over the warning: `scripts/cookie_check.sh cookies.txt <member_video_id> ./ytenv/bin/yt-dlp`.
- yt-dlp **rewrites** the cookie file as it runs, so a newer file timestamp does **not** mean
  you exported a fresh cookie. Test the content, not the mtime.

> 🔒 A cookie file is as sensitive as your login. Don't commit it (`.gitignore` blocks it)
> and delete it when you're done.

## Configuration

All language/domain settings live in `config.json` — subtitle languages, Whisper prompt
(domain jargon that cuts homophone errors), and a corrections dictionary for systematic
mishearings. See [`references/config.md`](references/config.md) for every field, and
[`references/config.zh-example.json`](references/config.zh-example.json) for a
Traditional-Chinese lecture example.

## Use as a Claude skill

This repo is also a Claude Code skill. Install it by cloning (or symlinking) into your
skills folder:

```bash
git clone https://github.com/jjohnnystwsss/yt-playlist-subs ~/.claude/skills/yt-playlist-subs
```

Then in Claude Code, a request like *"grab every video's transcript from this playlist"*
triggers it. `SKILL.md` is the instruction file Claude reads; the scripts are the same ones
`run.sh` calls.

## How it works

1. **Titles** — `yt-dlp --flat-playlist` → `titles.tsv`.
2. **Subtitles** — one pass with impersonation + cookies grabs manual and auto tracks.
3. **Classify** — subs written? no captions? members-only (`Join this channel`)?
4. **Audio** — download `bestaudio` for caption-less videos.
5. **Members** — repeat 2–4 with a member cookie.
6. **Whisper** — `whisper_transcribe.py`: VAD with a fallback, domain prompt, corrections,
   and a hallucination guard that discards invented text from silent clips.
7. **Assemble** — `assemble.py`: pick the best track per episode, clean the srt, apply
   corrections, and merge into one badged, episode-ordered markdown.

## Development

```bash
python3 -m pip install pytest
python3 -m pytest -q tests/      # pure-logic tests; no yt-dlp / faster-whisper needed
```

See [`CONTRIBUTING.md`](CONTRIBUTING.md).

## License

MIT — see [`LICENSE`](LICENSE).

---

## 中文說明

把**任何 YouTube 播放清單**變成一份乾淨、依集號排序的合併逐字稿,自動處理四種字幕情形:

| 情形 | 處理方式 |
|---|---|
| ✍️ 作者**手動字幕** | 直接抓(最準,最優先) |
| 🤖 **自動 / 機器翻譯字幕** | 抓原始語言軌,**避開**機翻雜訊軌 |
| 🎤 **無字幕** | 下載音檔,用 faster-whisper 本機轉錄 |
| 🔑 **會員專屬**影片 | 用匯出的會員 cookie,再走同樣邏輯 |

輸出是一份 markdown,每集標了來源徽章。它同時也是一個 **Claude skill**,clone 到技能資料夾後,
說一句「幫我抓這個清單的逐字稿」就會啟動。

> ⚠️ 僅供個人使用、研究與無障礙用途。請尊重 YouTube 服務條款與創作者權利,只抓你有權存取的內容。

### 快速開始

```bash
git clone https://github.com/jjohnnystwsss/yt-playlist-subs
cd yt-playlist-subs
./setup.sh                                     # 建 ytenv + whisperenv,驗證模擬可用
cp references/config.zh-example.json config.json   # 改語言 / Whisper 提示詞 / 校正字典
./run.sh "https://www.youtube.com/playlist?list=XXXX" [cookies.txt]
```

完整七步流程(可逐步手動執行)見 [`SKILL.md`](SKILL.md);設定欄位見 [`references/config.md`](references/config.md)。

### Cookie(最容易卡的一步)

- **公開影片**:主要靠瀏覽器模擬;帶登入 cookie 可避免 429。macOS 首次匯出 Chrome cookie 會跳一次鑰匙圈,按「允許」後重用匯出的 `cookies.txt`。
- **會員影片**:`--cookies-from-browser` 會被 YouTube 輪替而失效。**可靠作法**:裝「Get cookies.txt LOCALLY」擴充 →**無痕視窗**登入(要有會員的帳號)→ 開會員影片確認能播 →**先別關分頁**用擴充 Export →存成 `cookies.txt`,**匯完再關無痕視窗**。
- 兩個反直覺點:`rotated` 常是**軟警告**,實際照樣抓得到(用 `scripts/cookie_check.sh` 實測才準);yt-dlp 會**回寫** cookie 檔,mtime 變新**不代表**換了新 cookie。
- 🔒 cookie 等於登入權,別 commit(`.gitignore` 已擋),用完刪掉。

### 授權

MIT。歡迎 issue / PR,參與方式見 [`CONTRIBUTING.md`](CONTRIBUTING.md)。
