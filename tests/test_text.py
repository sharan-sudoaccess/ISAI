"""Tests for Unicode display-width helpers."""

from utils.text import char_width, display_width, pad, truncate


def test_char_width_basics() -> None:
    assert char_width("a") == 1
    assert char_width(" ") == 1
    assert char_width("日") == 2
    assert char_width("中") == 2
    assert char_width("🎵") == 2


def test_char_width_zero_width() -> None:
    assert char_width("\u0301") == 0  # combining acute accent
    assert char_width("\u200d") == 0  # zero-width joiner
    assert char_width("\n") == 0


def test_display_width_mixed() -> None:
    assert display_width("ab") == 2
    assert display_width("a日") == 3
    assert display_width("中文🎵") == 6


def test_truncate_fits() -> None:
    assert truncate("hello world", 20) == "hello world"
    assert display_width(truncate("hello world", 6)) <= 6


def test_truncate_wide_chars() -> None:
    text = "日本語テキスト"
    result = truncate(text, 6)
    assert display_width(result) <= 6
    assert result.endswith("…")


def test_pad() -> None:
    assert pad("ab", 4) == "  ab"
    assert pad("日", 4) == "  日"  # wide char occupies 2 columns
