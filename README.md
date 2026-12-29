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

[Install](#install) · [Connect a player](#connect-a-player) · [Widget](#desktop-widget) · [Languages](#languages) · [Controls](#controls) · [Themes](#themes-and-visualizers) · [Hyprland and Waybar](#hyprland-and-waybar) · [Troubleshooting](#troubleshooting) · [User guide](docs/guide.md)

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

**Choose one installation.** For a Hyprland shortcut or Waybar controls,
skip ahead to [desktop installation](#hyprland-and-waybar). For the terminal
and the separate Kitty widget, run these commands from the source folder
as your regular desktop user.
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

The examples below use `isai` for short. If your shell cannot find it,
use `~/.local/bin/isai` instead.

## First launch

Run `isai --setup` to choose your menu language, lyric preference, online
lookup and audio spectrum. Move between rows with ↑ and ↓, change values
with ← and →, then press **Enter** to save. **Esc** cancels. The silent
demo skips setup, so you can try it before choosing these settings.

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

## Desktop widget

For a separate Kitty window that follows Spotify, start a track and run

```sh
isai --toggle --player spotify --no-visualizer
```

Run the same command again to close the widget. If a widget is already
open, close it first to launch with different options.

| Where you want lyrics | Command |
| --- | --- |
| Standard terminal view | `isai` |
| Widget layout in the current terminal | `isai --widget` |
| Separate Kitty window | `isai --toggle` |
| Toggle the widget spectrum or open the widget | `isai --toggle-spectrum` |
| Separate window with a silent preview | `isai --toggle --demo` |
| Large lyrics in the current terminal | `isai --widget --view fullscreen` |
| One line with a timeline and no spectrum | `isai --widget --view minimal --no-visualizer` |
| Small window with nearby lines and controls | `isai --widget --view compact` |

<img src="docs/screenshots/widget.png" width="380" alt="ISAI widget with album cover, spectrum, captions, timeline and playback controls">

Click **Playing** or **Paused** to control playback. Click the timeline to
seek when the player supports it, or click a shortcut along the bottom.
Widen the window to put artwork and lyrics side by side. Fullscreen uses
the available terminal space. Maximize the window for a larger view.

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

To recreate the opening screenshot, run this from a clone of the repository.
If you installed the v0.20.0 ZIP, download [the example captions](examples/world.lrc)
into the `examples` folder first.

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

## Controls

These keys work while the lyrics are visible. Press **?** for help at any time
during playback.

| Key | Action |
| --- | --- |
| **Space** | Play or pause |
| `p` / `n` | Previous or next track, or step through captions in a demo |
| `s` / `o` | Open settings or go straight to privacy and providers |
| `/` / `i` | Search lyric languages or choose the menu language |
| `m` / `l` | Pick another lyric match or cycle local versions |
| `+` / `-` / `0` | Show lyrics 100 ms later, 100 ms earlier, or reset the song delay |
| `f` / `c` | Cycle layouts or toggle high contrast |
| `g` / `t` / `e` | Browse themes, cycle themes, or edit a copy of the palette |
| `v` / `b` / `B` | Toggle the spectrum, change its style, or cycle backgrounds |
| `q` | Quit ISAI |

**Save your preferences.** Press **s**, then **1** for General, **2** for
Lyrics, **3** for Visuals, or **4** for Privacy. Use the arrows to edit.
**Enter** saves and **Esc** discards changes. Private sessions keep changes
in memory only.

## Themes and visualizers

Run `isai --list-themes` to see installed themes. During playback, press
**g** to compare them using a sample in your lyric language.
Move with the arrows, press `*` to mark a favorite, and press **Enter**
to apply. For the German preview below, run
`isai --widget --languages-demo --language german` and press **g**.

![Eight theme palettes previewing the German greeting Guten Morgen zusammen](docs/screenshots/gallery-wide.png)

Try one of these combinations. Add `--player spotify` to follow Spotify only.

| Look | Command |
| --- | --- |
| Catppuccin with moving color bands | `isai --widget --theme catppuccin --background aurora` |
| Nord with a mirrored spectrum | `isai --widget --theme nord --visualizer --spectrum-style mirror` |
| Minimal lyrics with reduced motion | `isai --widget --view minimal --motion off --no-visualizer` |
| Colors from your [Wallust palette](integrations/README.md#wallust) | `isai --widget --theme wallust` |

During playback, lowercase **b** cycles bars, mirror, dots and wave.
**Shift+B** cycles Auto, Aurora, Tides and Solid backgrounds. Save a
favorite combination under **Settings → Visuals**.

The [live spectrum](docs/guide.md#live-spectrum) requires CAVA and reflects
all apps on your default audio output. Press **v** to switch it off or on.
The silent demo simulates the bars.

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
`./install.sh`. This backs up and edits the selected desktop files, then reloads Hyprland and Waybar.
The [desktop guide](integrations/README.md#jakoolit-and-kooldots) covers
JaKooLit Hyprlang, LinuxBeginnings KoolDots Lua, custom layouts, and rollback.

After installation, press **Super + Alt + M** to open or close the widget.
For a fresh installation without Waybar, use `./install.sh --no-waybar --check`
followed by `./install.sh --no-waybar`.

| On the Waybar song title | Action |
| --- | --- |
| Left-click | Open or close the widget |
| Middle-click | Toggle the spectrum and open the widget if needed |
| Right-click | Play or pause |
| Scroll up / down | Next or previous track |

Right-click and scrolling control real playback even during a demo.
To target Spotify from the bar, follow the [Waybar instructions](integrations/README.md#waybar).

## Troubleshooting

| Problem | First step |
| --- | --- |
| Waiting for a player | Start playback, run `playerctl -l`, then use the listed name with `isai --player NAME`. |
| Wrong lyrics | Press **m** to select a different match. |
| No lyrics | Press **o** to review online lookup or supply a [timed local file](docs/guide.md#tamil-and-local-lyrics). Some tracks lack timed lyrics. |
| Words appear too early or late | Press `+` to delay them or `-` to show them sooner. |
| Missing artwork | Use Kitty and widen the window. |
| Widget fails to open | Run `isai --toggle --check` to check the launcher and Kitty. |
| Missing fonts or tools | Run `isai --check` and review the [system packages](docs/dependencies.md). |

For more detail, see the [user guide](docs/guide.md) or check the installed
version with `isai --version`. To remove an integrated install, close ISAI
and run `./uninstall.sh --check` from the source folder. Review the files
it would restore before running `./uninstall.sh`.

## Contribute

Reports about language rendering and distribution compatibility are especially
welcome. [Open an issue](https://github.com/sharan-sudoaccess/isai/issues/new/choose)
with a synthetic example and your terminal size. Remove account details,
personal paths, and private track information from screenshots and logs.

[Contributing](CONTRIBUTING.md) · [Roadmap](docs/roadmap.md) · [Release notes](https://github.com/sharan-sudoaccess/isai/releases) · [MIT license](LICENSE)

ISAI takes its name from the Tamil word for music. The demo uses an AI-generated cover
and sample captions. Third-party music, lyrics and artwork belong to their
respective owners.
