"""Tests for the Layout geometry (anchoring, centering, truncation)."""

from renderer.layout import Layout


def test_default_size() -> None:
    layout = Layout()
    assert layout.width == 80
    assert layout.height == 24


def test_resize_clamps() -> None:
    layout = Layout(80, 24)
    layout.resize(0, 0)
    assert layout.width == 1
    assert layout.height == 1
    layout.resize(120, 40)
    assert (layout.width, layout.height) == (120, 40)


def test_anchor_row_centers() -> None:
    layout = Layout(80, 11)
    assert layout.anchor_row(0, 0) == 5  # middle of 11 rows


def test_anchor_row_respects_previous() -> None:
    layout = Layout(80, 11)
    assert layout.anchor_row(3, 0) == 5  # 3 previous lines must fit above
    assert layout.anchor_row(6, 0) == 6


def test_anchor_row_respects_following() -> None:
    layout = Layout(80, 11)
    assert layout.anchor_row(0, 4) == 5  # centered; 4 following lines still fit
    assert layout.anchor_row(0, 12) == 0  # clamped to the top


def test_center_col() -> None:
    layout = Layout(10, 5)
    assert layout.center_col("ab") == 4  # (10 - 2) // 2
    assert layout.center_col("x") == 4
    assert layout.center_col("") == 5
    assert layout.center_col("longer than screen") == 0  # clamped


def test_truncate_within_width() -> None:
    layout = Layout(10, 5)
    assert layout.truncate("hi") == "hi"


def test_truncate_adds_ellipsis() -> None:
    layout = Layout(10, 5)
    result = layout.truncate("abcdefghijklmnop")
    assert result.endswith("…")
    assert len(result) <= 10


def test_truncate_wide_chars() -> None:
    layout = Layout(6, 5)
    result = layout.truncate("日本語テキスト")
    assert result.endswith("…")
    assert len(result) <= 6


def test_fits() -> None:
    layout = Layout(5, 5)
    assert layout.fits("abcde")
    assert not layout.fits("abcdef")


def test_progress_bar_width_clamps() -> None:
    layout = Layout(10, 5)
    assert layout.progress_bar_width(0.5) == 5
    assert layout.progress_bar_width(0.0) == 0
    assert layout.progress_bar_width(1.0) == 10
    assert layout.progress_bar_width(1.5) == 10
    assert layout.progress_bar_width(-1) == 0
