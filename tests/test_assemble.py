"""Unit tests for the srt parsing + track-selection logic in scripts/assemble.py."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import assemble  # noqa: E402


def test_parse_srt_strips_and_dedups(tmp_path):
    srt = tmp_path / "s.srt"
    srt.write_text(
        "1\n00:00:01,000 --> 00:00:03,000\n<b>hello</b>\n\n"
        "2\n00:00:03,000 --> 00:00:05,000\nhello there\n\n"          # extends previous -> keep longer
        "3\n00:00:05,000 --> 00:00:06,000\nhello there\n",           # exact dup -> drop
        encoding="utf-8",
    )
    out = assemble.parse_srt(str(srt))
    assert out == "hello there"                                      # tag stripped, overlap collapsed


def test_parse_srt_unescapes_entities(tmp_path):
    srt = tmp_path / "s.srt"
    srt.write_text("1\n00:00:01,000 --> 00:00:02,000\nrock &amp; roll\n", encoding="utf-8")
    assert assemble.parse_srt(str(srt)) == "rock & roll"


def test_looks_machine_translated():
    # originals: 1-2 segments
    assert not assemble.looks_machine_translated("en")
    assert not assemble.looks_machine_translated("zh-Hant")
    assert not assemble.looks_machine_translated("pt-BR")
    # auto-translations: target + source => 3+ segments
    assert assemble.looks_machine_translated("en-zh-Hant")
    assert assemble.looks_machine_translated("zh-Hant-zh-TW")


def test_pick_lang_honours_priority():
    assemble.PRIORITY = ["zh-Hant", "zh-TW"]
    files = {"zh-TW": "a", "zh-Hant": "b", "en-zh-TW": "c"}
    lang, path = assemble.pick_lang(files)
    assert lang == "zh-Hant" and path == "b"


def test_pick_lang_neutral_avoids_translation():
    # With NO priority list, the heuristic must still avoid machine-translated tracks.
    assemble.PRIORITY = []
    files = {"zh-Hant-zh-TW": "t1", "zh-TW": "orig", "zh-Hans-zh-TW": "t2"}
    lang, path = assemble.pick_lang(files)
    assert lang == "zh-TW" and path == "orig"


def test_pick_lang_prefers_manual_over_translation_neutral():
    assemble.PRIORITY = []
    files = {"zh-Hant-zh-Hant": "auto", "zh-Hant": "manual", "zh-Hans-zh-Hant": "t"}
    lang, path = assemble.pick_lang(files)
    assert lang == "zh-Hant" and path == "manual"


def test_pick_lang_empty():
    assert assemble.pick_lang({}) == (None, None)


def test_fix_applies_corrections():
    assemble.CORR = {"teh": "the", "recieve": "receive"}
    assert assemble.fix("teh cat will recieve it") == "the cat will receive it"


def test_load_titles_parses_literal_backslash_t(tmp_path):
    # yt-dlp --print writes a LITERAL backslash-t, not a real tab.
    t = tmp_path / "titles.tsv"
    t.write_text("001\\taaa\\tEpisode One\n002\\tbbb\\tEpisode Two\n", encoding="utf-8")
    assemble.load_titles(str(t))
    assert assemble.idx2id["001"] == "aaa"
    assert assemble.idx2title["002"] == "Episode Two"
