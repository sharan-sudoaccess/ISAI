# Music Aesthetic — Folder Tree (target)

> Historical design notes. Some interfaces and platform assumptions have changed. See the [user guide](guide.md) for current behavior.

```
music-aesthetic/
├── main.py                     # Composition root, CLI entry
├── benchmark.py                # headless render/FPS/memory benchmark
├── pyproject.toml              # packaging + dev tool config
├── requirements.txt            # runtime deps
├── README.md
├── config/
│   ├── config.yaml             # runtime settings (user-editable)
│   ├── defaults.yaml           # compiled-in defaults
│   ├── __init__.py
│   ├── loader.py               # YAML -> Settings (validate/merge)
│   └── settings.py             # dataclass tree
│
├── wrappers/
│   ├── __init__.py             # re-exports all wrappers
│   ├── base.py                 # adapter interfaces (ports)
│   ├── spotify.py              # SpotifyWrapper (playerctl/MPRIS)
│   ├── lyrics.py               # LyricsWrapper (facade + fallback chain)
│   ├── kitty.py                # KittyWrapper (graphics protocol + ANSI)
│   ├── image.py                # ImageWrapper (download/resize/blur/gradient)
│   ├── cache.py                # CacheWrapper (JSON repo adapter)
│   └── theme.py                # ThemeWrapper (YAML themes)
│
├── providers/
│   ├── __init__.py
│   ├── base.py                 # Provider ABC (search/download/parse/validate)
│   ├── _client.py              # HttpClient (get_json/get_json_any)
│   ├── lrclib.py
│   ├── kugou.py
│   ├── netease.py
│   ├── qq.py
│   ├── musixmatch.py
│   └── factory.py              # ProviderFactory
│
├── services/                   # orchestration layer (threads + events)
│   ├── __init__.py
│   ├── polling.py              # PollingService (player -> TRACK_CHANGED)
│   ├── lyrics.py               # LyricsService (fetch -> LYRICS_READY)
│   ├── artwork.py              # ArtworkService (art -> ARTWORK_READY)
│   ├── animation.py            # AnimationService (tick -> ANIM_PULSE)
│   └── render.py               # RenderService (T4 subscriber -> Screen)
│
├── renderer/
│   ├── __init__.py
│   ├── frame.py                # Frame, FrameBuffer, Style, Cell
│   ├── screen.py               # Screen (diff repaint, resize)
│   ├── layout.py               # centered layout + scroll anchor + measurement
│   └── renderer.py             # Renderer (lines+progress+theme -> Frame)
│
├── animations/
│   ├── __init__.py
│   ├── easing.py               # Easing enum + interpolators
│   ├── engine.py               # Animation, AnimationEngine
│   └── factory.py              # AnimationFactory
│
├── lyrics/
│   ├── __init__.py
│   ├── model.py                # Track, LyricLine, Lyrics, PlaybackState
│   ├── lrc.py                  # LRC decode/encode
│   ├── pipeline.py             # validate/normalize/decode/dedupe/merge
│   └── sync.py                 # SyncEngine (bisect_right)
│
├── cache/
│   ├── __init__.py
│   ├── keys.py                 # stable cache-key derivation
│   ├── repository.py           # CacheRepository ABC (JSON now, SQLite later)
│   └── json_cache.py           # JsonCache impl (atomic writes, TTL)
│
├── theme/
│   ├── __init__.py
│   ├── model.py                # Theme, Palette, FontStyle, AnimConfig
│   ├── factory.py              # ThemeFactory
│   └── themes.py               # 8 built-in themes
│
├── utils/
│   ├── __init__.py
│   ├── events.py               # EventBus, Event, EventType
│   ├── log.py                  # structured logging + crash reporter
│   ├── timing.py               # Stopwatch, FramePacer, FPS meter
│   ├── text.py                 # display width, CJK/emoji/wide-char handling
│   ├── retry.py                # backoff + retry
│   └── mpris.py                # playerctl metadata parsing
│
├── assets/
│   ├── fonts/                  # optional bundled fonts
│   ├── themes/                 # user theme YAML overrides
│   └── artwork/                # cached album art (PNG)
│
├── logs/
│   ├── app.log                 # structured logs
│   └── crash/                  # crash reports
│
├── tests/
│   ├── __init__.py
│   ├── test_lrc.py
│   ├── test_sync.py
│   ├── test_text.py
│   ├── test_image.py
│   ├── test_pipeline.py
│   ├── test_layout.py
│   ├── test_screen.py           # diffing + image transmit-once
│   ├── test_render.py
│   ├── test_animation.py
│   ├── test_events.py
│   ├── test_cache.py
│   ├── test_artwork.py
│   ├── test_lyrics_wrapper.py
│   ├── test_theme.py
│   ├── test_spotify.py         # uses fake playerctl output
│   ├── test_providers.py       # fallback chain + string-shape regressions
│   ├── test_services.py        # polling, artwork, autosave services
│   └── test_fixtures.py        # recorded HTTP fixtures (offline)
│
└── docs/
    ├── architecture.md
    ├── class-diagram.md
    ├── sequence-diagram.md
    ├── dependency-graph.md
    ├── folder-tree.md
    ├── roadmap.md
    ├── dependencies.md
    └── api-contracts.md
```
