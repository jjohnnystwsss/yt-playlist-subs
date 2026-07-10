"""Unit tests for the pure helpers in scripts/whisper_transcribe.py.
These import the module WITHOUT faster-whisper installed (the model load lives in main())."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import whisper_transcribe as wt  # noqa: E402


def test_hallucination_subscribe_spam():
    assert wt.looks_hallucinated(["please subscribe and like", "thanks for watching"])
    assert wt.looks_hallucinated(["請不吝點贊 訂閱 轉發", "請按讚訂閱"])


def test_hallucination_looped_line():
    assert wt.looks_hallucinated(["hello"] * 8)


def test_hallucination_empty():
    assert wt.looks_hallucinated([])
    assert wt.looks_hallucinated(["", "  "])


def test_real_transcript_not_flagged():
    lines = [
        "Today we're covering the phosphocreatine energy system.",
        "It supplies ATP for very short, intense efforts.",
        "Then the glycolytic system takes over.",
        "Finally the oxidative system dominates for endurance.",
    ]
    assert not wt.looks_hallucinated(lines)


def test_sec2ts_format():
    assert wt.sec2ts(0) == "00:00:00,000"
    assert wt.sec2ts(3661.5) == "01:01:01,500"


def test_fix_applies_corrections(monkeypatch):
    monkeypatch.setattr(wt, "CORR", {"公骨": "肱骨"})
    assert wt.fix("這是公骨") == "這是肱骨"


def test_custom_hallucination_phrase(monkeypatch):
    # phrases added via config.hallucination_phrases should also be caught
    monkeypatch.setattr(wt, "HALLU", wt.DEFAULT_HALLU + ["buy my course"])
    assert wt.looks_hallucinated(["buy my course now", "buy my course link below"])
