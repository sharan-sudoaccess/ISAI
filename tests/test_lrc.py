"""Tests for the LRC parser/encoder."""

from lyrics.lrc import decode, encode


def test_decode_standard_lrc() -> None:
    text = "[ti:Hello]\n[ar:Adele]\n[00:01.50]line one\n[00:04.75]line two\n"
    lyrics = decode(text)
    assert lyrics.meta["ti"] == "Hello"
    assert len(lyrics.lines) == 2
    assert lyrics.lines[0].time_ms == 1500
    assert lyrics.lines[0].text == "line one"
    assert lyrics.lines[1].time_ms == 4750


def test_decode_multi_timestamp_line() -> None:
    text = "[00:10.00][00:20.00][00:30.00]chorus\n"
    lyrics = decode(text)
    assert [line.time_ms for line in lyrics.lines] == [10000, 20000, 30000]


def test_decode_offset_applied() -> None:
    text = "[offset:+500]\n[00:01.00]line\n"
    lyrics = decode(text)
    assert lyrics.lines[0].time_ms == 1500


def test_decode_fraction_digits() -> None:
    text = "[00:01.5]a\n[00:02.123]b\n[00:03]c\n"
    lyrics = decode(text)
    assert lyrics.lines[0].time_ms == 1500
    assert lyrics.lines[1].time_ms == 2123
    assert lyrics.lines[2].time_ms == 3000


def test_decode_skips_garbage() -> None:
    text = "[00:01.00]ok\nthis line has no timestamp\n[notatag]\n"
    lyrics = decode(text)
    assert len(lyrics.lines) == 1
    assert lyrics.lines[0].text == "ok"


def test_synced_flag() -> None:
    assert decode("[00:01.00]x\n").synced is True
    assert decode("plain text without timestamps\n").synced is False


def test_encode_roundtrip() -> None:
    original = decode("[ti:T]\n[ar:A]\n[00:01.00]one\n[00:02.50]two\n")
    encoded = encode(original)
    restored = decode(encoded)
    assert [line.time_ms for line in restored.lines] == [1000, 2500]
    assert restored.meta["ti"] == "T"


def test_trailing_offset_and_millisecond_round_trip() -> None:
    result = decode("[00:01.123]test\n[offset:100]")
    assert decode(encode(result)).lines[0].time_ms == 1223
