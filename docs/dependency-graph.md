# Music Aesthetic — Module Dependency Graph

> Historical design notes. Some interfaces and platform assumptions have changed. See the [user guide](guide.md) for current behavior.

Mermaid `flowchart` (direction top-to-bottom). Edges = import dependency.
**Rule enforced by architecture:** adapters depend on the core, never the
reverse. `main.py` is the only place that imports *everything*.

```mermaid
flowchart TB
    subgraph root["main.py (Composition Root)"]
        CR[CompositionRoot]
    end

    subgraph core["Domain Core (no external I/O)"]
        LYR[lyrics/]
        SYNC[sync engine]
        ANIM[animations/]
        REN[renderer/]
        THEME[theme/]
        EV[utils/events.py]
    end

    subgraph adapters["Wrappers / Adapters"]
        SW[SpotifyWrapper]
        LW[LyricsWrapper]
        KW[KittyWrapper]
        IW[ImageWrapper]
        CW[CacheWrapper]
        TW[ThemeWrapper]
    end

    subgraph providers["Lyrics Providers (strategies)"]
        LR[LRCLIB]
        KG[Kugou]
        NS[Netease]
        QQ[QQ Music]
        MX[Musixmatch]
        PF[ProviderFactory]
    end

    subgraph infra["Infrastructure"]
        CFG[config/]
        CACHE[cache/]
        UTIL[utils/]
    end

    CR --> CFG
    CR --> EV
    CR --> SW
    CR --> LW
    CR --> KW
    CR --> IW
    CR --> CW
    CR --> TW
    CR --> PF
    CR --> LYR
    CR --> ANIM
    CR --> REN
    CR --> THEME

    SW --> UTIL
    SW --> LYR
    SW --> EV

    LW --> PF
    LW --> LYR
    LW --> CACHE
    LW --> EV

    PF --> LR
    PF --> KG
    PF --> NS
    PF --> QQ
    PF --> MX
    LR --> UTIL
    KG --> UTIL
    NS --> UTIL
    QQ --> UTIL
    MX --> UTIL

    LYR --> SYNC
    LYR --> CACHE
    LYR --> UTIL

    ANIM --> THEME
    ANIM --> UTIL

    REN --> THEME
    REN --> KW
    REN --> ANIM
    REN --> LYR
    REN --> EV

    THEME --> UTIL
    THEME --> CFG

    KW --> UTIL
    IW --> UTIL
    CW --> CACHE
    CW --> UTIL
    TW --> THEME
    TW --> CFG

    CACHE --> UTIL
    CFG --> UTIL
```

## Dependency direction rules

- `providers/*`, `wrappers/*` → `utils/`, `lyrics/`, `cache/`, `config/` (allowed)
- `lyrics/`, `animations/`, `renderer/`, `theme/` → `utils/` only (allowed)
- `renderer/` → `wrappers/kitty.py` (allowed; terminal is an adapter)
- Nothing may import `main.py`.
- `providers/*` never import the renderer or the animation engine.
- Circular imports are forbidden by these one-way edges.

## Layering (dependency inversion)

```
        main.py
          │
   ┌──────┼─────────────────────────┐
 adapters  │                domain core
 (wrappers,│                (lyrics, animations,
  providers, │                renderer, theme)
  cache,image)│
          │                        │
        utils/config            utils/config
          │
      python stdlib + requests/PIL (only inside adapters)
```
