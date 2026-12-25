# Music Aesthetic — Class Diagram

> Historical design notes. Some interfaces and platform assumptions have changed. See the [user guide](guide.md) for current behavior.

Mermaid `classDiagram`. Every box maps 1:1 to a module in the source tree.
Arrows show composition / dependency direction (pointed → depends on).

```mermaid
classDiagram
    class EventBus {
        +subscribe(type, handler) int
        +unsubscribe(id)
        +publish(event)
    }

    class Event {
        +EventType type
        +object payload
        +datetime at
    }

    class EventType {
        TrackChanged
        PlaybackStarted
        PlaybackPaused
        PlaybackResumed
        Seeked
        LyricsLoaded
        LyricsFailed
        FrameReady
        ThemeChanged
        WindowResized
    }

    class Settings {
        +AppConfig app
        +ThemeConfig theme
        +ProviderConfig providers
        +LanguageConfig language
        +CacheConfig cache
        +ArtworkConfig artwork
    }

    class SpotifySource {
        <<interface>>
        +get_track() Track
        +get_playback() PlaybackState
    }

    class SpotifyWrapper {
        -playerctl: str
        +get_track() Track
        +get_playback() PlaybackState
    }

    class Track {
        +str title
        +str artist
        +str album
        +float duration
        +str art_url
        +str track_id
    }

    class PlaybackState {
        +bool playing
        +float position
        +str status
    }

    class LyricsProvider {
        <<interface>>
        +search(query) list[SearchResult]
        +download(result) bytes
        +parse(data) Lyrics
        +validate(lyrics) bool
    }

    class Provider {
        <<abstract>>
        +name str
        +search(query) list[SearchResult]
        +download(result) bytes
        +parse(data) Lyrics
        +validate(lyrics) bool
    }

    class LRCLIBProvider
    class KugouProvider
    class NeteaseProvider
    class QQProvider
    class MusixmatchProvider

    class ProviderFactory {
        +create(name) LyricsProvider
        +all() list[LyricsProvider]
    }

    class LyricsWrapper {
        -providers: list[LyricsProvider]
        -fallback_chain()
        +search(track) Lyrics
    }

    class Lyrics {
        +list[LyricLine] lines
        +dict meta
        +str source_provider
        +bool synced
    }

    class LyricLine {
        +float time_ms
        +str text
        +int index
    }

    class SyncEngine {
        +find_index(position_ms) int
    }

    class LyricsPipeline {
        +run(raw, provider) Lyrics
        -validate()
        -normalize()
        -decode()
        -dedupe()
        -merge()
    }

    class LRC {
        +decode(str) Lyrics
        +encode(Lyrics) str
    }

    class Animation {
        +str kind
        +float duration_ms
        +Easing easing
        +sample(t) float
    }

    class AnimationEngine {
        +play(animation) int
        +sample(id, t) float
        +tick(now_ms)
    }

    class Easing {
        <<enum>>
        LINEAR, EASE_IN, EASE_OUT, EASE_IN_OUT, CUBIC, SINE, EXPO
    }

    class AnimationFactory {
        +create(kind) Animation
    }

    class Frame {
        +int width
        +int height
        +cells
        +Image? artwork
    }

    class FrameBuffer {
        +put(x, y, char, style)
        +render() str
    }

    class Screen {
        +repaint(frame)
        +clear()
        +size() (w, h)
    }

    class Renderer {
        +render(current, previous, next, progress, theme) Frame
    }

    class Layout {
        +anchor_position()
        +center()
        +measure(text) int
    }

    class Theme {
        +Palette palette
        +FontStyle font
        +AnimConfig anim
        +ProgressBarStyle progress
    }

    class ThemeFactory {
        +create(name) Theme
        +names() list[str]
    }

    class ThemeWrapper {
        +load(name) Theme
    }

    class CacheRepository {
        <<interface>>
        +get(key) bytes|None
        +put(key, value)
        +has(key) bool
    }

    class JsonCache
    class CacheWrapper {
        -repo CacheRepository
        +get_lyrics(track) Lyrics|None
        +put_lyrics(track, lyrics)
    }

    class ImageSource {
        <<interface>>
        +fetch(url) Image
        +resize(image, size) Image
        +blur(image, r) Image
        +gradient(colors) Image
    }

    class ImageWrapper {
        +fetch(url) Image
        +resize(image, size) Image
        +blur(image, r) Image
        +gradient(colors) Image
    }

    class KittyWrapper {
        +image(frame) str
        +unicode(text) str
        +cellsize() (w, h)
    }

    class PollingService {
        -source SpotifySource
        -bus EventBus
        +run_forever()
    }

    class LyricsService {
        -wrapper LyricsWrapper
        -pipeline LyricsPipeline
        -bus EventBus
        +on_track_changed(ev)
    }

    class AnimationService {
        -engine AnimationEngine
        -bus EventBus
        +run_forever()
    }

    class CompositionRoot {
        +build() App
        +run()
    }

    SpotifyWrapper ..|> SpotifySource
    LRCLIBProvider --|> Provider
    KugouProvider --|> Provider
    NeteaseProvider --|> Provider
    QQProvider --|> Provider
    MusixmatchProvider --|> Provider
    Provider ..|> LyricsProvider
    LyricsWrapper o-- LyricsProvider : fallback chain
    ProviderFactory ..> LyricsProvider : creates
    JsonCache ..|> CacheRepository
    CacheWrapper o-- CacheRepository
    ImageWrapper ..|> ImageSource
    LyricsService --> LyricsWrapper
    LyricsService --> LyricsPipeline
    LyricsPipeline --> LRC
    LyricsPipeline --> SyncEngine
    LyricsWrapper --> Lyrics
    Lyrics o-- LyricLine
    Renderer --> Layout
    Renderer --> Theme
    ThemeWrapper --> ThemeFactory
    ThemeFactory --> Theme
    PollingService --> SpotifyWrapper
    PollingService --> EventBus
    LyricsService --> EventBus
    AnimationService --> AnimationEngine
    AnimationEngine --> Animation
    AnimationFactory --> Animation
    Renderer --> KittyWrapper
    Screen --> KittyWrapper
    CompositionRoot --> PollingService
    CompositionRoot --> LyricsService
    CompositionRoot --> AnimationService
    CompositionRoot --> Renderer
    CompositionRoot --> Settings
```
