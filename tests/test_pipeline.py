"""Tests for the lyrics pipeline."""

import pytest

from lyrics.pipeline import LyricsPipeline


def test_run_full_pipeline() -> None:
    raw = b"[00:01.00] first line  \n[00:02.00]second  line\n"
    lyrics = LyricsPipeline().run(raw, "kugou")
    assert lyrics.source_provider == "kugou"
    assert lyrics.lines[0].text == "first line"
    assert lyrics.lines[1].text == "second line"
    assert lyrics.lines[1].index == 1


def test_run_dedupes_adjacent() -> None:
    raw = b"[00:01.00]repeat\n[00:01.00]repeat\n[00:03.00]unique\n"
    lyrics = LyricsPipeline().run(raw, "lrclib")
    assert [line.text for line in lyrics.lines] == ["repeat", "unique"]


def test_run_merges_and_sorts() -> None:
    raw = b"[00:05.00]later\n[00:01.00]earlier\n"
    lyrics = LyricsPipeline().run(raw, "lrclib")
    assert lyrics.lines[0].text == "earlier"
    assert lyrics.lines[1].text == "later"


def test_encoding_detection_gbk() -> None:
    raw = "你".encode("gbk")
    lyrics = LyricsPipeline().run(b"[00:01.00]" + raw, "netease")
    assert lyrics.lines[0].text == "你"


def test_empty_input_raises() -> None:
    with pytest.raises(ValueError):
        LyricsPipeline().run(b"[00:01.00]\n", "lrclib")


def test_instrumental_empty_line_kept() -> None:
    raw = b"[00:01.00]sing\n[00:02.00]\n[00:03.00]end\n"
    lyrics = LyricsPipeline().run(raw, "lrclib")
    assert lyrics.lines[1].text == ""


def test_repeat_at_different_times_is_preserved() -> None:
    data = LyricsPipeline().run(b"[00:01][00:03]repeat", "test")
    assert [line.time_ms for line in data.lines] == [1000, 3000]
