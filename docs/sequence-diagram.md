# Music Aesthetic — Sequence Diagrams

> Historical design notes. Some interfaces and platform assumptions have changed. See the [user guide](guide.md) for current behavior.

Mermaid `sequenceDiagram`s for the four critical flows.

---

## 1. Track Change & Lyrics Fetch

```mermaid
sequenceDiagram
    autonumber
    participant T1 as PollingService (T1)
    participant BUS as EventBus
    participant T2 as LyricsService (T2)
    participant LW as LyricsWrapper
    participant PF as ProviderFactory
    participant P1 as LRCLIBProvider
    participant P2 as KugouProvider
    participant PL as LyricsPipeline
    participant CW as CacheWrapper
    participant T3 as AnimationService (T3)
    participant T4 as Renderer (T4)

    T1->>T1: poll playerctl every 250ms
    T1->>SPW as SpotifyWrapper: get_track()
    SPW-->>T1: Track (changed)
    T1->>BUS: publish(TrackChanged, track)

    BUS-->>T2: on_track_changed(track)
    T2->>CW: get_lyrics(track)
    CW-->>T2: None (cache miss)

    T2->>LW: fetch_lyrics(track)
    LW->>PF: providers in order
    LW->>P1: search(track)
    P1-->>LW: SearchResult
    LW->>P1: download(result)
    P1-->>LW: bytes
    LW->>PL: run(raw, "lrclib")
    PL-->>LW: Lyrics (synced)
    LW-->>T2: Lyrics

    T2->>CW: put_lyrics(track, lyrics)
    T2->>BUS: publish(LyricsLoaded, lyrics)

    BUS-->>T3: load into animation timeline
    BUS-->>T4: lyrics ready, mark frame dirty
    T3->>T4: next frame via bus
    T4->>T4: render(current/prev/next, progress, theme)
    T4->>T4: emit Kitty frame
```

---

## 2. Provider Fallback Chain (when LRCLIB fails)

```mermaid
sequenceDiagram
    autonumber
    participant T2 as LyricsService (T2)
    participant LW as LyricsWrapper
    participant P1 as LRCLIB
    participant P2 as Kugou
    participant P3 as Netease
    participant P4 as QQ Music
    participant P5 as Musixmatch
    participant BUS as EventBus

    T2->>LW: fetch_lyrics(track)
    LW->>P1: search()
    P1-->>LW: timeout (8s)
    LW->>P2: search()
    P2-->>LW: empty result
    LW->>P3: search()
    P3-->>LW: SearchResult
    LW->>P3: download()
    P3-->>LW: data
    LW->>P3: parse()/validate()
    P3-->>LW: Lyrics valid
    LW-->>T2: Lyrics (source=netease)
    T2->>BUS: publish(LyricsLoaded, lyrics)

    Note over LW: all providers failed → publish(LyricsFailed, "No Lyrics")
```

---

## 3. Playback Pause / Resume / Seek (Sync stays accurate)

```mermaid
sequenceDiagram
    autonumber
    participant T1 as PollingService (T1)
    participant BUS as EventBus
    participant T3 as AnimationService (T3)
    participant SE as SyncEngine
    participant T4 as Renderer (T4)

    T1->>SPW as SpotifyWrapper: get_playback()
    SPW-->>T1: {status: Paused, position: 65.4s}
    T1->>BUS: publish(PlaybackPaused, position)

    BUS-->>T3: freeze lyric index at position
    T3->>SE: find_index(65400ms)
    SE-->>T3: line_index = 42

    T1->>SPW: get_playback()
    SPW-->>T1: {status: Playing, position: 70.2s}
    T1->>BUS: publish(PlaybackResumed, position)
    T3->>T3: rebase clock to 70.2s
    T3->>T4: frame with current line 42

    T1->>SPW: get_playback()
    SPW-->>T1: {status: Playing, position: 12.9s}
    T1->>BUS: publish(Seeked, 12900ms)
    T3->>SE: find_index(12900ms)
    SE-->>T3: line_index = 3
    T3->>T4: jump-to-line animation
```

---

## 4. Rendering Loop (60 FPS, no flicker)

```mermaid
sequenceDiagram
    autonumber
    loop every 16.6ms
        T3->>AE as AnimationEngine: tick(now)
        AE-->>T3: sampled values (fade, glow, progress)
        T3->>T4: FrameRequest(now, lyrics, anim)
        T4->>T4: Layout.center(previous/current/next)
        T4->>T4: style lines (current highlighted, others dimmed)
        T4->>T4: compose FrameBuffer (dirty cells only)
        T4->>KW as KittyWrapper: emit diff
        KW-->>T4: bytes written
        T4->>BUS: publish(FrameReady, frame)
    end
```

---

## 5. Startup Sequence

```mermaid
sequenceDiagram
    autonumber
    participant M as main.py (Composition Root)
    participant CFG as ConfigLoader
    participant BUS as EventBus
    participant T1 as PollingService
    participant T2 as LyricsService
    participant T3 as AnimationService
    participant T4 as Renderer

    M->>CFG: load("config/config.yaml")
    CFG-->>M: Settings
    M->>BUS: new EventBus
    M->>M: build wrappers (spotify, lyrics, image, cache, theme, kitty)
    M->>M: build services with DI
    M->>T1: start
    M->>T2: start
    M->>T3: start
    M->>T4: start
    T4->>T4: first frame (branding + status)
    M->>M: wait on KeyboardInterrupt → graceful stop
```
