# Music Aesthetic

[![Linux checks](https://github.com/sharan-sudoaccess/music-aesthetic/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/sharan-sudoaccess/music-aesthetic/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/sharan-sudoaccess/music-aesthetic)](https://github.com/sharan-sudoaccess/music-aesthetic/releases/latest)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab)](pyproject.toml)
[![MIT license](https://img.shields.io/badge/license-MIT-36816d)](LICENSE)

**Follow synchronized lyrics in your Linux terminal.** Play a song in Spotify,
VLC, or another MPRIS player. Music Aesthetic follows the playback clock,
keeps the current line centered, and picks colors from the album cover.

![Music Aesthetic in Kitty with synchronized captions, sunset artwork and an audio spectrum](docs/screenshots/wide.png)

[Install](#install) · [Connect a player](#connect-a-player) · [Languages](#languages) · [Hyprland and Waybar](#hyprland-and-waybar) · [User guide](docs/guide.md)

## Install

Use **Linux and Python 3.12+**. Kitty supports artwork and shaped text.
Other true-color terminals can display lyrics using their own text renderer.

Choose your system packages for [Arch Linux](docs/dependencies.md#arch-linux),
[Fedora](docs/dependencies.md#fedora), or [Ubuntu](docs/dependencies.md#ubuntu).
Then clone the project or extract the [latest source ZIP](https://github.com/sharan-sudoaccess/music-aesthetic/releases/latest/download/music-aesthetic-source.zip).

```sh
git clone https://github.com/sharan-sudoaccess/music-aesthetic.git
cd music-aesthetic
```

From the source folder, run these commands as your regular desktop user.
The standalone installer creates a private Python environment and leaves
your desktop configuration alone.

```sh
./install.sh --standalone --check
./install.sh --standalone
~/.local/bin/music-aesthetic --check
~/.local/bin/music-aesthetic --widget --demo
```

The demo is silent and offline. Press **Space** to pause, **n** to step
through captions, and **q** to quit. Keep the source folder for
[uninstallation](docs/guide.md#install-just-the-app).

## Connect a player

Start a song, then run this in Kitty to follow Spotify even when another
app is playing a video.

```sh
~/.local/bin/music-aesthetic --widget --player spotify --no-visualizer
```

Omit `--player spotify` for automatic selection. Use `playerctl -l` to find
other player names. Music Aesthetic displays lyrics and sends playback
commands to your existing player. It includes no music or streaming account.

**Privacy.** On first launch you can turn off online searches and audio
monitoring. Online lookup can share song details with lyric services.
The optional CAVA spectrum measures desktop audio across apps. For local
lyrics only, run `~/.local/bin/music-aesthetic --widget --private`.
Read about [providers, artwork and storage](docs/guide.md#privacy-and-storage).

## Languages

Choose from **26 lyric presets** and switch menus between English and தமிழ்.
Kitty uses Pango, HarfBuzz and your installed fonts for Tamil shaping,
mixed scripts and right-to-left text. Word highlighting follows timestamps
in enhanced LRC files.

| Tamil · wrapped captions | Arabic · right-to-left highlighting |
| --- | --- |
| ![Tamil text wrapped across three lines](docs/screenshots/tamil-wrapped.png) | ![Arabic word highlighting in Kitty](docs/screenshots/rtl.png) |

```sh
~/.local/bin/music-aesthetic --widget --tamil-demo --ui-language ta
~/.local/bin/music-aesthetic --widget --languages-demo
```

தமிழில் பட்டிகளைக் காண **i** அழுத்தி, **தமிழ்** என்பதைத் தேர்ந்தெடுக்கவும்.
பாடல் மொழியைத் தேட **/** அழுத்தவும்.

For your own lyrics, put `Artist - Title.lrc` in
`~/.local/share/music-aesthetic/lyrics/`. You can also provide separately
timed translations and romanizations. The language preference helps select
existing lyrics. [Local file naming and timing](docs/guide.md#tamil-and-local-lyrics)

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

![Theme gallery comparing four palettes with Tamil captions](docs/screenshots/gallery-wide.png)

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
welcome. [Open an issue](https://github.com/sharan-sudoaccess/music-aesthetic/issues/new/choose)
with a synthetic example and your terminal size. Remove account details,
personal paths, and private track information from screenshots and logs.

[Contributing](CONTRIBUTING.md) · [Roadmap](docs/roadmap.md) · [Release notes](https://github.com/sharan-sudoaccess/music-aesthetic/releases) · [MIT license](LICENSE)

Music Aesthetic is an independent project. The demo uses an AI-generated cover
and sample captions. Third-party music, lyrics and artwork belong to their
respective owners.
