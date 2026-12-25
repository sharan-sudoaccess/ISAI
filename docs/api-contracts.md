# Music Aesthetic — API Contracts

> Historical design notes. Some interfaces and platform assumptions have changed. See the [user guide](guide.md) for current behavior.

Every public interface in the system. All times are **milliseconds** unless
stated. All text is `str` (Unicode). No function returns `None` where a value
is semantically required — exceptions signal failure.

---

## 1. Domain Models (`lyrics/model.py`)

### `Track` (dataclass, frozen)
```python
@dataclass(frozen=True, slots=True)
class Track:
    track_id: str      # stable id: "{artist} - {title}".lower() (hash for url)
    title: str
    artist: str
    album: str = ""
    duration_ms: int = 0
    art_url: str | None = None
```

### `PlaybackState` (dataclass, frozen)
```python
@dataclass(frozen=True, slots=True)
class PlaybackState:
    playing: bool
    position_ms: int        # 0..duration
    status: str             # "Playing" | "Paused" | "Stopped"
    track_id: str | None    # None when nothing loaded
```

### `LyricLine` (dataclass, frozen)
```python
@dataclass(frozen=True, slots=True)
class LyricLine:
    time_ms: int            # >= 0, strictly increasing after pipeline
    text: str               # may be "" (instrumental), UTF-8
    index: int              # ordinal after pipeline
```

### `Lyrics` (dataclass, frozen)
```python
@dataclass(frozen=True, slots=True)
class Lyrics:
    lines: tuple[LyricLine, ...]      # sorted by time_ms, validated
    source_provider: str               # "lrclib" | "kugou" | ...
    synced: bool                       # True if any line has time_ms > 0
    language: str = "unknown"
    duration_ms: int = 0
    meta: dict[str, str] = field(default_factory=dict)
    cached_at: int | None = None       # epoch ms when read from cache

    def line_at(self, position_ms: int) -> int: ...  # delegated to SyncEngine
```

### Invariants
- `lines` is always sorted by `time_ms`.
- Empty text lines are legal and render as blank.
- Duplicate timestamps are merged by the pipeline (never two lines at the same
  time) unless `synced=False`.

---

## 2. Spotify Port (`wrappers/base.py` → `wrappers/spotify.py`)

```python
class SpotifySource(ABC):
    """Adapter port for a music player (MPRIS)."""
    @abstractmethod
    def get_track(self) -> Track: ...
    @abstractmethod
    def get_playback(self) -> PlaybackState: ...
    @abstractmethod
    def player_available(self) -> bool: ...
    @abstractmethod
    def close(self) -> None: ...
```

### `SpotifyWrapper`
```python
class SpotifyWrapper(SpotifySource):
    def __init__(self, playerctl_bin: str = "playerctl",
                 poll_interval_ms: int = 250, log: LogManager) -> None: ...
    def get_track(self) -> Track: ...
    def get_playback(self) -> PlaybackState: ...
    def player_available(self) -> bool: ...
    def close(self) -> None: ...
```
- **Contract:** raises `PlayerUnavailableError` if `playerctl` exits non-zero
  or no player is found. Raises `PlayerError` for malformed output. Never
  blocks longer than `poll_interval_ms * 3`.
- **Track change detection:** caller compares `track_id` across polls.
- Position comes from `playerctl position` (seconds float → `int(ms)`).

---

## 3. Lyrics Provider Port (`providers/base.py`)

```python
@dataclass(frozen=True, slots=True)
class SearchResult:
    provider: str
    id: str                 # provider-native id
    title: str
    artist: str
    duration_ms: int = 0
    extra: dict = field(default_factory=dict)   # provider-specific tokens

class Provider(ABC):
    name: ClassVar[str]     # "lrclib", "kugou", ...
    timeout_seconds: float

    @abstractmethod
    def search(self, track: Track, timeout_seconds: float | None = None) -> list[SearchResult]: ...
    @abstractmethod
    def download(self, result: SearchResult, timeout_seconds: float | None = None) -> bytes: ...
    @abstractmethod
    def parse(self, data: bytes) -> Lyrics: ...
    @abstractmethod
    def validate(self, lyrics: Lyrics) -> bool: ...
```
- **Contract:** `search` returns `[]` (never raises) when nothing matches;
  raises `ProviderError` on transport failure (caught by LyricsWrapper to move
  to next provider). `download` returns raw bytes (LRC text or JSON).
  `parse` returns a `Lyrics` even if unsynced (e.g. plain text). `validate`
  returns `False` if `lines` is empty or duration sanity fails.
- Providers MUST NOT import renderer/animation/theme.

### `ProviderFactory`
```python
class ProviderFactory:
    def __init__(self, order: list[str], timeout_seconds: float) -> None: ...
    def create(self, name: str) -> Provider: ...
    def chain(self) -> list[Provider]: ...   # ordered per config
```

---

## 4. Lyrics Facade (`wrappers/lyrics.py`)

```python
class LyricsWrapper:
    def __init__(self, factory: ProviderFactory, pipeline: LyricsPipeline,
                 cache: CacheWrapper, log: LogManager) -> None: ...

    def fetch_lyrics(self, track: Track) -> Lyrics:
        """Cache-first, then provider fallback chain, then raises NoLyricsError."""
        ...
    def fetch_lyrics_async(self, track: Track) -> asyncio.Future[Lyrics]: ...
```
- **Fallback semantics:** iterate providers in configured order; first provider
  that returns a *validated* `Lyrics` wins. Timeouts skip to the next provider.
  All providers exhausted → raise `NoLyricsError` (caller publishes
  `LyricsFailed`).
- **Race safety:** every `fetch` call is tagged with the current `track_id`;
  late results for an old track are dropped.

---

## 5. Lyrics Pipeline (`lyrics/pipeline.py`)

```python
class LyricsPipeline:
    def run(self, raw: bytes, provider: str) -> Lyrics: ...
    def validate(self, lyrics: Lyrics) -> bool: ...
    def normalize(self, lyrics: Lyrics) -> Lyrics: ...
    def decode(self, raw: bytes) -> str: ...        # detect utf-8/gbk/latin-1
    def dedupe(self, lines: list[LyricLine]) -> list[LyricLine]: ...
    def merge(self, lines: list[LyricLine]) -> list[LyricLine]: ...  # sort + clamp
```
- Pipeline order: `decode → parse → validate → normalize → dedupe → merge`.

---

## 6. Sync Engine (`lyrics/sync.py`)

```python
class SyncEngine:
    def __init__(self, times_ms: list[int]) -> None: ...
    def find_index(self, position_ms: int) -> int:
        """index of the last line with time_ms <= position_ms.
        Uses bisect_right (O(log n)); returns -1 before first timestamp."""
        ...
    def rebase(self, position_ms: int) -> None: ...   # on seek/resume
```
- Accuracy target: ±20 ms. `times_ms` is pre-sorted once at load; the engine
  never re-scans the list per frame.

---

## 7. Animation Engine (`animations/engine.py`, `animations/easing.py`)

```python
class Easing(Enum):
    LINEAR = "linear"
    EASE_IN = "ease_in"
    EASE_OUT = "ease_out"
    EASE_IN_OUT = "ease_in_out"
    CUBIC = "cubic"
    SINE = "sine"
    EXPO = "expo"

    def apply(self, t: float) -> float: ...   # 0<=t<=1 -> eased 0..1

@dataclass(frozen=True, slots=True)
class Animation:
    kind: str                    # "fade" | "slide" | "scale" | "glow" |
                                 # "pulse" | "progress" | "zoom"
    duration_ms: int
    easing: Easing
    start: float = 0.0
    end: float = 1.0

class AnimationEngine:
    def __init__(self, fps: int = 60) -> None: ...
    def play(self, anim: Animation) -> int: ...       # returns anim id
    def stop(self, anim_id: int) -> None: ...
    def sample(self, anim_id: int, now_ms: int) -> float: ...  # eased 0..1
    def tick(self, now_ms: int) -> None: ...          # prune finished
```
- `sample` returns `end` after duration; finished animations are auto-pruned
  on `tick`.

### `AnimationFactory`
```python
class AnimationFactory:
    def create(self, kind: str, theme: AnimConfig) -> Animation: ...
```

---

## 8. Renderer (`renderer/renderer.py`, `frame.py`, `layout.py`)

```python
@dataclass(frozen=True, slots=True)
class Style:
    fg: str | None = None       # hex "#RRGGBB" or ANSI name
    bg: str | None = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    glow: bool = False          # renderer expands to background halo

@dataclass(frozen=True, slots=True)
class Cell:
    char: str
    style: Style

class Frame:
    width: int
    height: int
    cells: list[list[Cell | None]]   # None = unchanged from previous frame
    artwork_placement: ImagePlacement | None = None

class Renderer:
    def __init__(self, kitty: KittyWrapper, layout: Layout, theme: Theme) -> None: ...

    def render(self,
               current: LyricLine,
               previous: tuple[LyricLine, ...],
               following: tuple[LyricLine, ...],
               progress: float,          # 0.0..1.0 of current line
               anim_values: dict[str, float],   # per-line fade/glow/slide
               artwork: Image | None) -> Frame: ...

    def set_theme(self, theme: Theme) -> None: ...
```
- **Contract:** Renderer knows nothing about providers or players — it receives
  fully-computed lines + progress + theme and returns a `Frame`. All styling
  decisions (dim/highlight/glow) live here.

### `Screen`
```python
class Screen:
    def repaint(self, frame: Frame) -> None: ...  # diff, emit only changed cells
    def clear(self) -> None: ...
    def size(self) -> tuple[int, int]: ...
    def handle_resize(self) -> bool: ...
```

---

## 9. Kitty Wrapper (`wrappers/kitty.py`)

```python
class KittyWrapper:
    def __init__(self, out: TextIO = sys.stdout) -> None: ...
    def enter_alt_screen(self) -> None: ...
    def exit_alt_screen(self) -> None: ...
    def hide_cursor(self) -> None: ...
    def show_cursor(self) -> None: ...
    def move_to(self, x: int, y: int) -> str: ...
    def styled(self, text: str, style: Style) -> str: ...   # ANSI SGR
    def reset(self) -> str: ...
    def image_png(self, png_bytes: bytes, x: int, y: int,
                  w_cells: int, h_cells: int, transparent: bool = True) -> str: ...
    def supports_graphics(self) -> bool: ...   # check TERM == "kitty" + probe
    def refresh(self) -> None: ...
```

---

## 10. Image Wrapper (`wrappers/image.py`)

```python
class ImageWrapper:
    def __init__(self, artwork_dir: Path, max_size: int = 120) -> None: ...
    def fetch(self, url: str, timeout: float = 5.0) -> Image | None: ...
    def resize(self, image: Image, size: int) -> Image: ...
    def blur(self, image: Image, radius: float) -> Image: ...
    def gradient_overlay(self, image: Image, colors: list[tuple[int, int, int]],
                         alpha: float = 0.35) -> Image: ...
    def encode_png(self, image: Image) -> bytes: ...
    def cache_path(self, url: str) -> Path: ...
```
- `Image` is `PIL.Image.Image`. All IO happens on caller thread; renderer only
  receives an already-decoded `Image` (or `None`).

---

## 11. Cache (`cache/repository.py`, `cache/json_cache.py`, `wrappers/cache.py`)

```python
class CacheRepository(ABC):
    @abstractmethod
    def get(self, key: str) -> bytes | None: ...
    @abstractmethod
    def put(self, key: str, value: bytes) -> None: ...
    @abstractmethod
    def delete(self, key: str) -> None: ...
    @abstractmethod
    def has(self, key: str) -> bool: ...
    @abstractmethod
    def flush(self) -> None: ...

class JsonCache(CacheRepository):
    def __init__(self, cache_dir: Path, ttl_days: int = 30) -> None: ...
    # atomic writes (temp file + rename), per-key JSON metadata

class CacheWrapper:
    def __init__(self, repo: CacheRepository, keys: KeyBuilder) -> None: ...
    def get_lyrics(self, track: Track) -> Lyrics | None: ...
    def put_lyrics(self, track: Track, lyrics: Lyrics) -> None: ...
    def get_artwork(self, url: str) -> Image | None: ...
    def put_artwork(self, url: str, image: Image) -> None: ...
```
- Keys: `f"lyrics:{track_id}:{provider}"` and `f"art:{sha1(url)[:12]}"`.

---

## 12. Theme (`theme/model.py`, `theme/factory.py`, `wrappers/theme.py`)

```python
@dataclass(frozen=True, slots=True)
class Palette:
    accent: str; background: str; text: str; dim: str
    highlight_bg: str; progress_fg: str; progress_bg: str
    glow: str; error: str; border: str

@dataclass(frozen=True, slots=True)
class FontStyle:
    name: str; size: int; bold: bool; italic: bool

@dataclass(frozen=True, slots=True)
class AnimConfig:
    speed: float; fade_ms: int; slide_ms: int; glow_ms: int
    pulse_ms: int; easing: str

class Theme:
    name: str
    palette: Palette
    font: FontStyle
    anim: AnimConfig
    progress_bar: ProgressBarStyle
    blur: bool
    transparency: float

class ThemeFactory:
    def names(self) -> list[str]: ...
    def create(self, name: str) -> Theme: ...
```
- Built-ins: `spotify`, `apple-music`, `catppuccin`, `tokyo-night`, `gruvbox`,
  `nord`, `dracula`, `minimal`.

---

## 13. Event Bus (`utils/events.py`)

```python
class EventType(Enum):
    TrackChanged, PlaybackStarted, PlaybackPaused, PlaybackResumed,
    Seeked, LyricsLoaded, LyricsFailed, FrameReady, ThemeChanged,
    WindowResized = range(10)

@dataclass(frozen=True, slots=True)
class Event:
    type: EventType
    payload: object
    at_ms: int

class EventBus:
    def subscribe(self, type_: EventType, handler: Callable[[Event], None]) -> int: ...
    def unsubscribe(self, sub_id: int) -> None: ...
    def publish(self, type_: EventType, payload: object = None) -> None: ...
    def clear(self) -> None: ...
```
- Subscribers run synchronously on the publisher's thread — handlers must be
  cheap; heavy work (download, render) is queued in the owning service thread.

---

## 14. Config (`config/loader.py`, `config/settings.py`)

```python
class Settings:
    app: AppConfig; theme: ThemeConfig; providers: ProviderConfig
    language: LanguageConfig; cache: CacheConfig; artwork: ArtworkConfig

class ConfigLoader:
    def __init__(self, repo_path: Path, user_path: Path | None = None) -> None: ...
    def load(self) -> Settings: ...   # raises ConfigError on invalid YAML
    def validate(self, settings: Settings) -> None: ...
    def reload(self) -> Settings: ...
```

---

## 15. Services (T1/T2/T3, in `main.py`)

```python
class PollingService:    # T1
    def __init__(self, source: SpotifySource, bus: EventBus,
                 log: LogManager, interval_ms: int = 250) -> None: ...
    def run_forever(self, stop: threading.Event) -> None: ...

class LyricsService:     # T2
    def __init__(self, wrapper: LyricsWrapper, pipeline: LyricsPipeline,
                 bus: EventBus, log: LogManager) -> None: ...
    def on_track_changed(self, ev: Event) -> None: ...   # spawns async fetch

class AnimationService:  # T3
    def __init__(self, engine: AnimationEngine, bus: EventBus,
                 log: LogManager, fps: int = 60) -> None: ...
    def run_forever(self, stop: threading.Event) -> None: ...
```

---

## 16. Exceptions (module `utils/errors.py`)

```python
class MusicAestheticError(Exception): ...      # base
class ConfigError(MusicAestheticError): ...
class PlayerUnavailableError(MusicAestheticError): ...
class PlayerError(MusicAestheticError): ...
class ProviderError(MusicAestheticError): ...
class NoLyricsError(MusicAestheticError): ...
class CacheError(MusicAestheticError): ...
class RenderError(MusicAestheticError): ...
```

---

## 17. Entrypoint (`main.py`)

```
usage: main.py [-h] [-c CONFIG] [-t THEME] [-f FPS] [--no-artwork] [--check]

  -c, --config PATH   config file (default: ~/.config/music-aesthetic/config.yaml)
  -t, --theme NAME    override theme (spotify, apple-music, catppuccin, ...)
  -f, --fps INT       override render fps
  --no-artwork        disable album art / graphics protocol
  --check             validate config + dependency availability, then exit 0/1
  -v, --verbose       debug logging
```

Exit codes: `0` clean, `1` fatal error (crash report written to logs/crash/).
