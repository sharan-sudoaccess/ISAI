# ![ISAI — Your music. In sync. In your terminal.](assets/banner.svg)

[![Linux checks](https://github.com/sharan-sudoaccess/ISAI/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/sharan-sudoaccess/ISAI/actions/workflows/test.yml)
[![Release](https://img.shields.io/github/v/release/sharan-sudoaccess/ISAI)](https://github.com/sharan-sudoaccess/ISAI/releases/latest)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776ab)](pyproject.toml)
[![MIT license](https://img.shields.io/badge/license-MIT-36816d)](LICENSE)
[![Downloads](https://img.shields.io/github/downloads/sharan-sudoaccess/ISAI/total?label=downloads)](https://github.com/sharan-sudoaccess/ISAI/releases)
[![Stars](https://img.shields.io/github/stars/sharan-sudoaccess/ISAI?style=flat)](https://github.com/sharan-sudoaccess/ISAI/stargazers)

**ISAI shows synchronized lyrics in your Linux terminal.** Play a track in
Spotify, VLC or another MPRIS player. Follow each line in your terminal
or bring up a separate Kitty widget with album artwork and a live spectrum.

[Install](#install) · [Quick start](#quick-start) · [Widgets](#desktop-widget) · [Hyprland](#hyprland-and-waybar) · [Languages](#languages) · [Controls](#controls) · [Themes](#themes-and-visualizers) · [FAQ](docs/faq.md) · [User guide](docs/guide.md)

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/screenshots/wide.png">
  <img src="assets/demos/lyrics.gif" alt="ISAI steps through English, Spanish, German and Hindi captions with sunset artwork and a simulated spectrum">
</picture>

[Still image](docs/screenshots/wide.png) · [Silent demos](docs/demos.md) · [Example captions](examples/world.lrc)

## Features

- **Timing.** Highlight words in enhanced LRC files and adjust delays per song.
- **Languages.** Choose from 26 lyric presets, with font fallback and right-to-left rendering in Kitty.
- **Appearance.** Compare eight built-in themes, edit colors and choose a layout for your screen.
- **Local lyrics.** Switch between timed originals, translations and romanizations, even offline.

## Quick start

Already installed? Start Spotify, play a song and run this in Kitty.

```sh
isai --widget --player spotify --no-visualizer
```

For a separate window, use `isai --toggle --player spotify --no-visualizer`.
Press **?** for help and **q** to quit.

## Install

[Download v0.27.1](https://github.com/sharan-sudoaccess/ISAI/releases/tag/v0.27.1)
for Arch Linux, Fedora 44 or Ubuntu 24.04 and 26.04. This preview fixes Pango
text shaping in shared installations and lets you close the first-run screen
with the same shortcut that opened it.

**Sharing a computer?** [Install ISAI once for all users](docs/system-install.md)
with an Ubuntu, Fedora or Arch package, or use `./install.sh --system`.
Each account gets its own settings and Wallust colors.

Use **Linux and Python 3.12+**. Choose your system packages below. Kitty
supports artwork and shaped text. Other terminals use native text rendering.

| Distribution | Package instructions | Standalone installer coverage |
| --- | --- | --- |
| Arch Linux | [pacman](docs/dependencies.md#arch-linux) | Arch base container |
| Fedora | [dnf](docs/dependencies.md#fedora) | Fedora 44 |
| Ubuntu | [apt](docs/dependencies.md#ubuntu) | 24.04 and 26.04 LTS |
| Debian | [apt](docs/dependencies.md#debian-and-opensuse) | Debian 13 |
| openSUSE | [zypper](docs/dependencies.md#debian-and-opensuse) | Tumbleweed |

See [compatibility and test coverage](docs/compatibility.md) for package, installer
and desktop checks.
Moving from Music Aesthetic? Read the [upgrade guide](docs/guide.md#upgrading-from-music-aesthetic).

Clone the project or extract the [latest source ZIP](https://github.com/sharan-sudoaccess/ISAI/releases/latest/download/isai-source.zip).

```sh
git clone https://github.com/sharan-sudoaccess/ISAI.git isai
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

Start playback in your player first. Choose a command below.

| Player | Command |
| --- | --- |
| Spotify | `isai --widget --player spotify` |
| VLC | `isai --widget --player vlc` |
| Another MPRIS player | Run `playerctl -l`, then `isai --widget --player NAME` |
| Automatic selection | `isai --widget` |

ISAI displays lyrics and sends playback
commands to your existing player. It includes no music or streaming account.

**Privacy.** On first launch you can turn off online searches and audio
monitoring. Online lookup can share song details with lyric services.
The optional CAVA spectrum measures desktop audio across apps. For local
lyrics only, run `~/.local/bin/isai --widget --private`.
Read about [providers, artwork and storage](docs/guide.md#privacy-and-storage).

## Desktop widget

[Watch the widget open and close](assets/demos/widget.gif) · [Compare layouts](assets/demos/layouts.gif) · [Widget guide](docs/widgets.md)

For a separate Kitty window that follows Spotify, start a track and run

```sh
isai --toggle --player spotify --no-visualizer
```

Run the same command again to close the widget. If a widget is already
open, close it first to launch with different options.

The [v0.27.1 preview](https://github.com/sharan-sudoaccess/ISAI/releases/tag/v0.27.1) includes the [responsive player](docs/screenshots/player-wide.png) by default.

| Where you want lyrics | Command |
| --- | --- |
| Responsive player with artwork and controls | `isai` |
| Original centered lyrics (v0.26+) | `isai --view lyrics` |
| Player with the configured widget spectrum | `isai --widget` |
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

[Watch the language demo](assets/demos/languages.gif). Press **/** to find a lyric language. Try **English**, **Español**,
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

[Watch settings navigation](assets/demos/settings.gif) · [Configuration examples](docs/configuration.md)

## Themes and visualizers

[Theme guide](docs/themes.md) · [Gallery demo](assets/demos/themes.gif) · [Spectrum demo](assets/demos/spectrum.gif)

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

[![Floating ISAI lyrics on Hyprland with a Waybar button](docs/screenshots/hyprland-floating.png)](docs/hyprland.md)

[Set up floating lyrics](docs/hyprland.md) · [Watch the toggle](assets/demos/widget-toggle.gif) · [Compare Wallust colors](docs/hyprland.md#follow-wallust-colors)

**Using KoolDots?** The [v0.27.1 preview guide](docs/kooldots.md) covers
setup, Rofi, fullscreen behavior, placement, optional autostart and removal.
Use a checkout of this branch or the preview ZIP for the new commands.
The v0.20.0 stable ZIP uses the [previous installer](https://github.com/sharan-sudoaccess/ISAI/blob/v0.20.0/integrations/README.md).

Already installed the standalone preview at the default location? Run
`isai doctor`, then `isai integrate --check`. Review the files before
`isai integrate --apply`. Add `--waybar` to both integration commands
for a bar control.

For a fresh installation choose one option in `./install.sh --wizard --check`,
then use `./install.sh --wizard` to install. The installer backs up the selected
files before editing and reloading. See [desktop setup](integrations/README.md)
for JaKooLit Hyprlang, current KoolDots Lua and custom layouts.

**Super + Alt + M** opens or closes the widget. When the selected bar already
lists MPRIS or custom/playerctl, the installer adds a **♫** button that
only toggles lyrics. Otherwise you get the following controls.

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

## Community

[Get help](SUPPORT.md) · [FAQ](docs/faq.md) · [Roadmap](docs/roadmap.md) · [Changelog](CHANGELOG.md) · [Contribute](CONTRIBUTING.md)

Help improve ISAI by reviewing a language sample, sharing an original theme
or reporting a desktop setup issue. Include your terminal dimensions and a
short invented example. Follow the [code of conduct](CODE_OF_CONDUCT.md).
[Report security concerns privately](SECURITY.md).

Maintained by [@sharan-sudoaccess](https://github.com/sharan-sudoaccess).
[Meet the contributors](https://github.com/sharan-sudoaccess/ISAI/graphs/contributors).

## Acknowledgments

ISAI takes its name from the Tamil word for music. Thanks to the projects
behind Kitty, MPRIS, playerctl, Pango, HarfBuzz, Noto, CAVA and Wallust,
and to the Hyprland, Waybar, JaKooLit and KoolDots communities.

[MIT license](LICENSE) · [Artwork and demo credits](assets/README.md).
Third-party music, lyrics and artwork belong to their respective owners.
