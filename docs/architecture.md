# Music Aesthetic — Complete Software Architecture

> Historical design notes. Some interfaces and platform assumptions have changed. See the [user guide](guide.md) for current behavior.

A production-quality, Spotify-style synchronized-lyrics terminal application
that runs inside the **Kitty terminal** on **Ubuntu Linux**.

---

## 1. Vision & Boundaries

| Attribute | Decision |
|---|---|
| Platform | Ubuntu Linux, Kitty terminal |
| Python | 3.12+ |
| Music source | Spotify via **MPRIS** (`playerctl`) — *no* Spotify Web API |
| Lyrics | Multi-provider with fallback chain |
| Rendering | ANSI + Kitty graphics protocol (album art, blur, gradients) |
| UI style | Instagram Story / Apple Music / Spotify inspired, centered lyrics |
| Output | Single screen, 60 FPS, no flicker |

### Non-goals
- No GUI toolkit (this is a TUI).
- No Spotify Web API / OAuth.
- No audio decoding.
- SQLite cache is a *future* milestone (JSON now, SQLite interface pre-designed).

---

## 2. Architectural Style

**Hexagonal (Ports & Adapters) core + Event-Driven shell.**

- The *domain core* (lyrics model, sync engine, animation math, renderer) knows
  **nothing** about playerctl, HTTP, or the terminal.
- All external I/O flows through **adapters** (wrappers) that implement the
  *ports* (interfaces) the core defines.
- An **Event Bus** decouples the four runtime threads. Nobody calls anybody
  directly across thread boundaries; they publish/subscribe.
- A **Composition Root** (`main.py`) wires everything with constructor
  **dependency injection**. No globals, no singletons.

```
 External world                    Ports (interfaces)               Domain core
─────────────────────┐         ┌──────────────────────┐        ┌────────────────────┐
 playerctl / MPRIS  ─┤         │  SpotifySource       │        │  Track / Playback  │
 LRC HTTP providers ─┤         │  LyricsProvider      │        │  LyricsPipeline    │
 Kitty terminal     ─┤────────▶│  ImageSource         │───────▶│  SyncEngine        │
 filesystem cache   ─┤         │  CacheRepository     │        │  AnimationEngine   │
 YAML config        ─┘         │  ThemeProvider       │        │  Renderer          │
                               └──────────────────────┘        └────────────────────┘
        (adapters/wrappers)            (protocols)               (pure logic)
```

---

## 3. Design Patterns Used

| Pattern | Where | Why |
|---|---|---|
| **Adapter** | `wrappers/` (`SpotifyWrapper`, `KittyWrapper`, `ImageWrapper`, `LyricsWrapper`) | Shield the core from playerctl, terminal escape codes, PIL, HTTP |
| **Strategy** | `providers/*` (LRCLIB, Kugou, Netease, QQ, Musixmatch) | Swappable lyric lookups behind one interface |
| **Factory** | `ProviderFactory`, `ThemeFactory`, `AnimationFactory` | Create providers/themes/animations by name without `if` chains |
| **Observer / Event Bus** | `utils/events.py` | 4-thread decoupling; pub/sub for track/playback/lyrics/frame events |
| **Repository** | `cache/` (`CacheRepository`) | Abstract data access; JSON now, SQLite later behind the same API |
| **Wrapper** | `wrappers/` | Every external dependency has exactly one owned wrapper |
| **Dependency Injection** | `main.py` (Composition Root) | Explicit wiring; testable; no global mutable state |
| **Builder / Pipeline** | `lyrics/pipeline.py` | Chained normalize → dedupe → merge → encode |
| **Singleton (controlled)** | `utils/log.py` `LogManager` | Single structured logger instance created by the root only |

---

## 4. Runtime Threading Model

Four worker threads, coordinated by the Event Bus. The UI thread never blocks.

| Thread | Owner | Responsibility | Cadence |
|---|---|---|---|
| T1 | `PollingService` | Poll `playerctl` metadata (track, state, position) | ~250 ms (2.5 Hz); position re-poll on seek |
| T2 | `LyricsService` | Download + parse lyrics on `TrackChanged` | on-demand |
| T3 | `AnimationService` | Frame timing, easing, interpolation | 16.6 ms (60 FPS) |
| T4 | `Renderer` | Compose + emit Kitty/ANSI frame | 16.6 ms (60 FPS) |

- Only **T4** writes to the terminal; only **T4** and **T3** touch the frame buffer.
- T1/T2 only publish events; never touch the terminal.
- Thread safety: `EventBus` has a single internal lock; shared state is
  immutable dataclasses handed off between threads.

### Why 4 threads (and not async-only)
- `playerctl` is a subprocess; HTTP is blocking I/O.
- The render loop must own wall-clock timing to hit 60 FPS deterministically.
- Async alone would serialize network I/O with rendering; threads + event bus
  give natural isolation. (FastAPI-style `asyncio` is used *inside* T2 for
  concurrent provider probing, not across the app.)

---

## 5. Data Flow (end-to-end)

```
 playerctl (MPRIS)
        │  poll (T1)
        ▼
 TrackChanged ──▶ LyricsService (T2) ──▶ Providers (LRCLIB→…→Musixmatch)
        │                                   │ raw LRC / bytes
        ▼                                   ▼
 PlaybackStarted / Paused              LyricsPipeline: validate → normalize →
                                                     encoding → dedupe → merge
        │                                        │
        ▼                                        ▼
 SyncEngine (bisect_right, <20ms)      LyricsLoaded / LyricsFailed (Event)
        │                                        │
        ▼                                        ▼
 AnimationService (T3) ──▶ Frame ──▶ Renderer (T4) ──▶ Kitty Frame
```

---

## 6. Module Responsibilities

### `config/`
- `settings.py` — `Settings` dataclass tree parsed from YAML.
- `loader.py` — loads `config/config.yaml`, merges with user overrides, validates.
- `defaults.yaml` / `config.yaml` — runtime configuration.

### `wrappers/`
- `spotify.py` — `SpotifyWrapper` (port `SpotifySource`): wraps `playerctl` CLI.
- `lyrics.py` — `LyricsWrapper` (port `LyricsProvider`): facade + fallback chain.
- `kitty.py` — `KittyWrapper`: ANSI + Kitty graphics protocol emission.
- `image.py` — `ImageWrapper` (port `ImageSource`): download/resize/blur/gradient.
- `cache.py` — `CacheWrapper` (port `CacheRepository`): JSON persistence.
- `theme.py` — `ThemeWrapper`: loads themed palettes from YAML.

### `providers/`
- `base.py` — `Provider` ABC: `search()`, `download()`, `parse()`, `validate()`.
- `lrclib.py`, `kugou.py`, `netease.py`, `qq.py`, `musixmatch.py` — strategies.
- `factory.py` — `ProviderFactory`.

### `lyrics/`
- `model.py` — `LyricLine`, `Lyrics` dataclasses (LRC + sync + metadata).
- `lrc.py` — LRC encode/decode, timestamp parsing.
- `pipeline.py` — validate → normalize → encoding → dedupe → merge.
- `sync.py` — `SyncEngine` (binary search `bisect_right`, drift correction).

### `animations/`
- `easing.py` — `Easing` functions (linear, ease-in/out, cubic, sine, expo).
- `engine.py` — `AnimationEngine`, `Animation` (fade/slide/scale/glow/pulse/zoom/progress).
- `factory.py` — `AnimationFactory`.

### `renderer/`
- `frame.py` — `Frame` (immutable), `FrameBuffer`.
- `screen.py` — `Screen` (full repaint, no-flicker compose).
- `layout.py` — centered layout math (relative-to-middle, scroll anchor).
- `renderer.py` — `Renderer`: (current/prev/next lines, progress, theme) → Frame.

### `theme/`
- `model.py` — `Theme`, `Palette`, `FontStyle`, `AnimConfig`.
- `themes.py` — built-ins: spotify, apple-music, catppuccin, tokyo-night,
  gruvbox, nord, dracula, minimal.
- `factory.py` — `ThemeFactory`.

### `cache/`
- `repository.py` — `CacheRepository` ABC (get/put, TTL).
- `json_cache.py` — JSON-backed repository (SQLite later).
- `keys.py` — cache key hashing for track + provider.

### `utils/`
- `events.py` — `EventBus`, `Event`, enum of event types, `EventSubscriber`.
- `log.py` — structured JSON logging (`LogManager`), crash reporter.
- `timing.py` — `Stopwatch`, frame pacing / FPS meter.
- `text.py` — string width, truncation, Unicode/CJK width, emoji-safe.
- `retry.py` — backoff + retry decorator.
- `mpris.py` — dataclasses for metadata + position helpers.

### `assets/`
- `fonts/` — bundled fonts for optional kitty images.
- `themes/` — user-editable theme YAML.
- `artwork/` — cached album art.

### `main.py`
- Composition Root: build config → wrappers → services → threads → run loop.
- Top-level exception → crash report in `logs/crash/`.

---

## 7. Fault Tolerance & Error Handling

| Failure | Behaviour |
|---|---|
| Spotify not running | Banner "Spotify is not running", poll retry, graceful UI |
| Provider timeout (any) | move to next provider in chain (strategy), log warning |
| All providers fail | show "No Lyrics" state (still animate progress bar) |
| Malformed LRC | discard line(s), keep valid timestamps; log error |
| Network down | serve cached lyrics if present; retry with backoff |
| Kitty resize | `WindowResized` event → re-layout, repaint once |
| Track switch mid-download | abort stale request via request token, ignore late result |
| Rendering exception | renderer thread catches, emits black frame, logs, recovers |

---

## 8. Configuration (`config/config.yaml`)

```yaml
app:
  fps: 60
  animation_speed: 1.0
  transparency: 0.25
theme:
  name: spotify
  accent: "#1DB954"
providers:
  order: [lrclib, kugou, netease, qq, musixmatch]
  timeout_seconds: 8
language:
  preference: original
cache:
  enabled: true
  ttl_days: 30
  artwork: true
  blur: true
artwork:
  show: true
  blur_radius: 40
  gradient: true
  size: 120
```

---

## 9. Performance Targets

| Metric | Target |
|---|---|
| Cold start | < 1 s |
| Track switch | < 500 ms |
| Render loop | 60 FPS (16.6 ms/frame) |
| CPU | < 5% (idle under 2%) |
| Memory | < 100 MB RSS |
| Sync accuracy | ±20 ms |

### How targets are met
- `bisect_right` sync: O(log n) per frame, never a linear scan.
- Frame buffer diff: only changed cells emitted (Kitty/ANSI diff).
- Lazy artwork: artwork decoded once per track, cached in memory by hash.
- No per-frame allocation of big structures; preallocated `FrameBuffer`.
