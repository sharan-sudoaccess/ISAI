# ISAI

[![Linux checks](https://github.com/sharan-sudoaccess/isai/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/sharan-sudoaccess/isai/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/sharan-sudoaccess/isai)](https://github.com/sharan-sudoaccess/isai/releases/latest)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab)](pyproject.toml)
[![MIT license](https://img.shields.io/badge/license-MIT-36816d)](LICENSE)

**Follow synchronized lyrics in your Linux terminal.** Play music in Spotify,
VLC, or another MPRIS player. ISAI follows the playback clock, highlights
the current line, and picks colors from the album cover.

Choose from **26 lyric language presets**, load your own LRC files, or
follow timed translations alongside your music.

![ISAI showing “Under the same sky” in English, Spanish, German, and Hindi next to sunset artwork](docs/screenshots/wide.png)

[Install](#install) · [Connect a player](#connect-a-player) · [Languages](#languages) · [Hyprland and Waybar](#hyprland-and-waybar) · [User guide](docs/guide.md)

## Install

Already using Music Aesthetic? See the [upgrade guide](docs/guide.md#upgrading-from-music-aesthetic)
to keep your settings, local lyrics and desktop shortcuts.

Use **Linux and Python 3.12+**. Kitty supports artwork and shaped text.
Other true-color terminals can display lyrics using their own text renderer.

Choose your system packages for [Arch Linux](docs/dependencies.md#arch-linux),
[Fedora](docs/dependencies.md#fedora), or [Ubuntu](docs/dependencies.md#ubuntu).
Then clone the project or extract the [latest source ZIP](https://github.com/sharan-sudoaccess/isai/releases/latest/download/isai-source.zip).

```sh
git clone https://github.com/sharan-sudoaccess/isai.git
cd isai
```

From the source folder, run these commands as your regular desktop user.
The standalone installer creates a private Python environment and leaves
your desktop configuration alone.

```sh
./install.sh --standalone --check
./install.sh --standalone
~/.local/bin/isai --check
~/.local/bin/isai --widget --demo
```

The demo is silent and offline. Press **Space** to pause, **n** to step
through captions, and **q** to quit. Keep the source folder for
[uninstallation](docs/guide.md#install-just-the-app).

## Connect a player

Start a song, then run this in Kitty to follow Spotify even when another
app is playing a video.

```sh
~/.local/bin/isai --widget --player spotify --no-visualizer
```

Omit `--player spotify` for automatic selection. Use `playerctl -l` to find
other player names. ISAI displays lyrics and sends playback
commands to your existing player. It includes no music or streaming account.

**Privacy.** On first launch you can turn off online searches and audio
monitoring. Online lookup can share song details with lyric services.
The optional CAVA spectrum measures desktop audio across apps. For local
lyrics only, run `~/.local/bin/isai --widget --private`.
Read about [providers, artwork and storage](docs/guide.md#privacy-and-storage).

## Languages

Press **/** to find a lyric language. Try **English**, **Español**,
**Deutsch**, or **हिन्दी** in the silent demo. Press **n** and **p** to
step through [all 26 presets](docs/guide.md#multilingual-lyrics).

| Spanish · Español | Hindi · हिन्दी |
| --- | --- |
| ![Spanish word highlighting in Buenos días a todos](docs/screenshots/spanish.png) | ![Hindi captions rendered in Devanagari](docs/screenshots/hindi.png) |

```sh
~/.local/bin/isai --widget --languages-demo --language spanish
~/.local/bin/isai --widget --languages-demo --language hindi
```

To try the opening screenshot, run this from the repository root with
[the example captions](examples/world.lrc).

```sh
~/.local/bin/isai --widget --demo --lrc examples/world.lrc
```

In Kitty, ISAI uses Pango and HarfBuzz to shape text and highlight words
in reading order, including [right-to-left Arabic](docs/screenshots/rtl.png).
Press **i** to choose a menu language independently of lyric language.

For local lyrics, put `Artist - Title.lrc` in `~/.local/share/isai/lyrics/`.
ISAI selects existing lyrics and can switch between separately timed
translations and romanizations. It does not generate translations.
[Local file naming and timing](docs/guide.md#tamil-and-local-lyrics)

## Make it yours

| Key | Action |
| --- | --- |
| `?` · `s` | Show shortcuts or open settings |
| `/` · `i` | Search lyric languages or choose the interface language |
| `m` · `l` | Find another match or cycle local versions |
| `+` · `-` · `0` | Show lyrics later, earlier, or reset the song delay |
| `g` · `e` | Browse themes or edit a palette |
| `f` · `B` | Change the layout or background |
| `o` · `q` | Review privacy settings or quit |

Press **g** to compare themes with a sample in your preferred lyric language.
To see the gallery below, start `isai --widget --languages-demo --language german`
and press **g**.

![Eight theme palettes previewing the German greeting Guten Morgen zusammen](docs/screenshots/gallery-wide.png)

Explore [all controls](docs/guide.md#controls), [themes](docs/guide.md#theme-gallery),
[high contrast and reduced motion](docs/guide.md#accessibility), or
[troubleshooting](docs/guide.md#data-and-troubleshooting).

## Hyprland and Waybar

Desktop integration is optional. If you installed the standalone app above,
use [manual snippets](integrations/README.md#generate-local-snippets).
For a fresh integrated install, preview the files first.

```sh
./install.sh --check
```

Review the paths and **Super + Alt + M** shortcut before running
`./install.sh`. Add `--no-waybar` to both commands for Hyprland alone.
The [desktop guide](integrations/README.md#jakoolit-and-kooldots) covers
JaKooLit Hyprlang, LinuxBeginnings KoolDots Lua, custom layouts, and rollback.

## Contribute

Reports about language rendering and distribution compatibility are especially
welcome. [Open an issue](https://github.com/sharan-sudoaccess/isai/issues/new/choose)
with a synthetic example and your terminal size. Remove account details,
personal paths, and private track information from screenshots and logs.

[Contributing](CONTRIBUTING.md) · [Roadmap](docs/roadmap.md) · [Release notes](https://github.com/sharan-sudoaccess/isai/releases) · [MIT license](LICENSE)

ISAI takes its name from the Tamil word for music. The demo uses an AI-generated cover
and sample captions. Third-party music, lyrics and artwork belong to their
respective owners.
