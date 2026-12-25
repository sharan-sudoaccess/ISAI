"""Offline checks for the Unicode renderer, settings, and language matching."""

import threading
from dataclasses import replace
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from config.languages import LANGUAGES, detect, language_bonus
from config.loader import ConfigLoader
from config.settings import LANGUAGE_OPTIONS, LanguageConfig
from lyrics.local import load_local
from main import _parse_args
from renderer.frame import Frame, Label, Style
from renderer.menu import Menu
from renderer.typography import available, render_label, supported, wrap_active
from tests.test_services import _make_render_service, _track
from utils.errors import ConfigError
from utils.events import EventType

SAMPLES = tuple(LANGUAGES)[1:]


def _label(text: str, name: str) -> Label:
    return Label(
        text,
        0,
        48,
        2,
        True,
        "#fffefe",
        True,
        None,
        "#ff6611",
        1.0,
        LanguageConfig(preference=name, engine="pango"),
    )


@pytest.mark.parametrize("name", SAMPLES)
def test_language_coverage(name: str) -> None:
    sample = LANGUAGES[name].sample
    assert detect(sample, name) == name
    assert language_bonus("[ar:Music]\n[00:03]" + sample, name) > 0
    assert language_bonus(f"[lang:{LANGUAGES[name].tag}]\n[00:03]" + sample, name) == 6
    if not supported(name):
        pytest.skip("Needs Pango and fonts for " + name)
    label = _label(sample, name)
    for font in ("sans", "serif", "system"):
        configured = replace(label, language=replace(label.language, font=font))
        png = render_label(configured, (10, 21))
        assert png
        with Image.open(BytesIO(png)) as strip:
            assert strip.size == (480, 42)
            box = strip.getbbox()
            assert box and box[0] > 0 and box[1] >= 0 and box[2] < 480 and box[3] <= 42
        assert render_label(configured, (10, 21)) is png
        pending = render_label(replace(configured, highlight=0), (10, 21))
        assert pending and pending != png
        assert render_label(replace(configured, highlight=len(sample)), (10, 21)) == png


@pytest.mark.parametrize("name", SAMPLES)
def test_line_breaks_keep_absolute_word_positions(name: str) -> None:
    if not supported(name):
        pytest.skip("Pango or language fonts missing")
    sample = LANGUAGES[name].sample
    text = ("" if name in ("chinese", "traditional", "japanese") else " ").join([sample] * 4)
    opts = LanguageConfig(preference=name)
    block = wrap_active(text, 32, (10, 21), 1.0, 8, opts)
    assert block and 2 <= len(block.parts) <= 3
    assert "".join(p.replace(" ", "") for _, p in block.parts) == text.replace(" ", "")
    frame = Frame(32, 8, opts)
    boundary = block.parts[1][0]
    block.draw(frame, 0, 0, 32, Style(fg="#eeeeee", bold=True), boundary, "#bbbbbb")
    assert frame.labels[0].highlight == len(block.parts[0][1])
    assert frame.labels[2].highlight == 0
    for i, (offset, part) in enumerate(block.parts):
        assert text[offset : offset + len(part)] == part
        assert render_label(frame.labels[2 * i], (10, 21))
    assert wrap_active(text, 32, (10, 21), 1, 8, replace(opts, wrap="fit")) is None


def test_literal_markup_and_language_hints() -> None:
    assert detect("東京", "japanese") == "japanese"
    assert detect("世界", "traditional") == "traditional"
    assert language_bonus("[ar:English]\n[00:02]தமிழ்", "english") == 0
    assert language_bonus("[00:02]繁體中文", "traditional") > language_bonus(
        "[00:02]简体中文", "traditional"
    )
    if not supported("original"):
        pytest.skip("missing fonts")
    label = _label("தமிழ் <welcome> & 日本語 · 한국어 · हिन्दी", "original")
    png = render_label(replace(label, highlight=12), (11, 22))
    assert png and png != render_label(label, (11, 22))


def test_missing_pango_and_text_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    frame = Frame(42, 6, LanguageConfig(engine="text"))
    frame.label(0, "తెలుగు", Style(), 0, 42, shaped=True)
    assert not frame.labels
    assert "తెలుగు" in "".join(c.char for c in frame.cells[0] if c)
    monkeypatch.setattr("renderer.typography._bindings", lambda: None)
    assert not available()
    assert render_label(_label("こんにちは", "japanese"), (12, 24)) is None
    assert wrap_active("こんにちは", 20, (12, 24), 1.0, 8) is None


def test_menu_and_previous_settings(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    prefs = tmp_path / "preferences.yaml"
    config.write_text("app: {tamil_scale: 1.2}\nlanguage: {preference: tamil}\n")
    loader = ConfigLoader(Path("config"), config, prefs)
    assert loader.load().app.lyric_scale == 1.2
    service = _make_render_service()
    menu = Menu(service._theme, None, 1.1, True, 0, 1)
    for i, (option, values) in enumerate(LANGUAGE_OPTIONS.items(), 6):
        menu.selection = i
        start = values.index(getattr(menu.language, option))
        for value in values[start:] + values[:start]:
            assert getattr(menu.language, option) == value
            for width, height in ((28, 12), (62, 28)):
                frame = menu.frame(width, height, True)
                assert any(c and c.char == "›" for row in frame.cells for c in row)
            menu.change("l", service._theme_wrapper)
    service._preferences = prefs
    service._menu = menu
    menu.language = LanguageConfig(
        "hindi", "pango", "serif", "semibold", "relaxed", "fit", "romanized", "rtl"
    )
    service._edit_menu("\r")
    assert loader.load().language == menu.language == service._language
    assert loader.load().app.lyric_scale == 1.1
    prefs.write_text("language: {weight: invalid}")
    with pytest.raises(ConfigError):
        loader.load()


def test_preview_and_local_version(monkeypatch: pytest.MonkeyPatch) -> None:
    args = _parse_args(["--languages-demo", "--language", "korean"])
    assert args.demo and args.language == "korean"
    demo = load_local(args.lrc)
    assert all(line.spans for line in demo.lines)
    assert [line.text for line in demo.lines[: len(SAMPLES)]] == [
        LANGUAGES[name].sample for name in SAMPLES
    ]
    service = _make_render_service()
    track = _track()
    service._bus.publish(EventType.TRACK_CHANGED, track)
    service._bus.publish(EventType.LYRICS_LOADED, (track, load_local(Path("services/tamil.lrc"))))
    service._drain_events()
    service._clock.update(False, 3500)
    service._apply_language(LanguageConfig(version="translation"))
    assert service._lyrics and service._lyrics.source_provider == "translation"
    assert service._clock.position_ms() == 3500
    monkeypatch.setattr(service, "_read_keys", lambda: "sjq")
    service._handle_input(threading.Event())
    assert service._language.version == "translation"


def test_language_refresh_uses_its_own_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from config.settings import Settings
    from main import CompositionRoot
    from services.lyrics import LyricsService
    from utils.events import Event
    from utils.log import LogManager

    monkeypatch.setattr("main.CACHE_DIR", tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    app = CompositionRoot(Settings(), LogManager(tmp_path / "logs", console=False), _parse_args([]))
    wrapper = app._lyrics_wrapper
    track = _track()
    english = load_local(Path("services/tamil.translation.lrc"))
    tamil = load_local(Path("services/tamil.lrc"))
    wrapper._cache.put_lyrics(track, english)
    wrapper.set_language("tamil")
    assert wrapper._cache.get_lyrics(track) is None
    wrapper._cache.put_lyrics(track, tamil)
    wrapper.set_language("original")
    assert wrapper.fetch_lyrics(track).lines == english.lines
    lyrics = LyricsService(wrapper, app._bus, app._log)
    stop = threading.Event()
    results = []

    def loaded(event: Event) -> None:
        results.append(event.payload[1].lines)
        stop.set()

    app._bus.subscribe(EventType.LYRICS_LOADED, loaded)
    app._bus.publish(EventType.LANGUAGE_CHANGED, ("tamil", track))
    worker = threading.Thread(target=lyrics.run, args=(stop,), daemon=True)
    worker.start()
    worker.join(timeout=2)
    stop.set()
    app.cleanup()
    assert results == [tamil.lines]


def test_narrow_status_keeps_clock() -> None:
    from utils.text import display_width

    service = _make_render_service()
    service._layout.resize(34, 18)
    service._track = _track()
    service._lyrics = load_local(Path("services/languages.lrc"))
    service._clock.update(False, 7000)
    line = service._status_prefix("local")
    assert "00:07 / 02:00" in line and display_width(line) <= 34


@pytest.mark.parametrize("name", ("arabic", "urdu", "persian"))
def test_rtl_initial_word_and_alignment(name: str) -> None:
    if not supported(name):
        pytest.skip("Pango or language fonts missing")
    text = LANGUAGES[name].sample
    label = replace(
        _label(text, name),
        color="#ff0000",
        pending="#0000ff",
        center=False,
        highlight=text.index(" ") + 1,
    )
    png = render_label(label, (10, 21))
    assert png
    with Image.open(BytesIO(png)) as strip:
        first = strip.getchannel("R").getbbox()
        rest = strip.getchannel("B").getbbox()
        assert first and rest and first[0] > rest[2] and first[2] >= 477
    ltr = replace(label, language=replace(label.language, direction="ltr"))
    aligned = render_label(ltr, (10, 21))
    assert aligned
    with Image.open(BytesIO(aligned)) as strip:
        bounds = strip.getbbox()
        assert bounds and bounds[0] <= 3


@pytest.mark.parametrize(
    ("direction", "expected"), [("auto", "rtl"), ("ltr", "ltr"), ("rtl", "rtl")]
)
def test_mixed_paragraph_keeps_direction_on_continuations(direction: str, expected: str) -> None:
    if not supported("arabic"):
        pytest.skip("Needs Arabic fonts")
    text = "صباح الخير للجميع  Hello World (2026)  الاختبار التالي هنا"
    opts = LanguageConfig(direction=direction)
    block = wrap_active(text, 20, (10, 21), 1.0, 8, opts)
    assert block
    frame = Frame(20, 8, opts)
    end = text.index("World")
    block.draw(frame, 0, 0, 20, Style(), end, "#aaaaaa")
    for i, (start, part) in enumerate(block.parts):
        label = frame.labels[2 * i]
        assert label.language.direction == expected
        assert label.text == text[start : start + len(part)]
        assert label.highlight == max(0, min(end - start, len(part)))
        assert render_label(label, (10, 21))


@pytest.mark.parametrize("text", ["γειά", "שלום", "გამარჯობა", "Բարեւ", "e\u0301"])
def test_scripts_without_a_preset_are_shaped(text: str) -> None:
    frame = Frame(24, 4)
    frame.label(0, text, Style(), 0, 24)
    assert frame.labels[0].text == text
    frame.label(1, "●  PLAYING", Style(), 0, 24)
    assert 1 not in frame.labels
    assert text in "".join(c.char for c in frame.cells[0] if c)
    if supported("original"):
        assert render_label(frame.labels[0], (12, 24))


def test_terminal_wrap_keeps_graphemes_and_offsets() -> None:
    opts = LanguageConfig(engine="text")
    block = wrap_active("中文漢字世界", 4, None, 1, 6, opts)
    assert block and block.parts == ((0, "中文"), (2, "漢字"), (4, "世界"))
    block = wrap_active("e\u0301e\u0301 e\u0301e\u0301", 2, None, 1, 4, opts)
    assert block and block.parts == ((0, "e\u0301e\u0301"), (5, "e\u0301e\u0301"))


def test_shared_script_hints_and_language_tags() -> None:
    assert detect("नमस्कार", "marathi") == "marathi"
    assert detect("صبح", "urdu") == "urdu"
    assert detect("தமிழ்", "spanish") == "tamil"
    assert detect("שלום") == "original"
    assert language_bonus("[lang:es-MX]Hola", "spanish") > language_bonus("Hola", "spanish")
    assert language_bonus("[language:pt]Olá", "spanish") == 0
    assert language_bonus("[ar:Artist][ti:Title]مرحبا", "english") == 0


def test_locale_local_priority_and_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from lyrics.local import track_path
    from tests.test_lyrics_wrapper import TRACK, _build

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    wrapper = _build(tmp_path / "cache", [])
    default = track_path(TRACK)
    default.parent.mkdir(parents=True)
    default.write_text("[00:00]Hello")
    preferred = track_path(TRACK, "arabic")
    assert preferred.name == "Artist - Song.ar.lrc"
    preferred.write_text("[00:00]مرحبا")
    preferred.with_suffix(".translation.lrc").write_text("[00:01]Hello")
    assert wrapper.fetch_lyrics(TRACK).lines[0].text == "Hello"
    wrapper.set_language("arabic")
    local = wrapper.fetch_lyrics(TRACK)
    assert local.lines[0].text == "مرحبا"
    assert local.variants[0].lines[0].time_ms == 1000
    preferred.write_text("invalid")
    assert wrapper.fetch_lyrics(TRACK).lines[0].text == "Hello"


@pytest.mark.parametrize(
    ("tag", "preset"),
    [
        ("language:zh-Hant-TW", "traditional"),
        ("lang:ja-JP", "japanese"),
        ("lang:zh_CN", "chinese"),
        ("language:other", "original"),
    ],
)
def test_auto_locale_from_lyrics_does_not_change_preferences(tag: str, preset: str) -> None:
    from lyrics.lrc import decode

    service = _make_render_service()
    service._select_version(decode(f"[{tag}]\n[00:00]世界"))
    assert service._render_language().preference == preset
    assert service._language.preference == "original"
    service._apply_language(LanguageConfig(preference="korean"))
    assert service._render_language().preference == "korean"


def test_legacy_cannot_claim_mixed_rtl_text(monkeypatch: pytest.MonkeyPatch) -> None:
    from renderer.tamil import compatible

    assert compatible("தமிழ் · Hello")
    mixed = "தமிழ் · مرحبا"
    assert not compatible(mixed)
    monkeypatch.setattr("renderer.typography._bindings", lambda: None)
    label = replace(_label(mixed, "original"), language=LanguageConfig())
    assert render_label(label, (11, 22)) is None
