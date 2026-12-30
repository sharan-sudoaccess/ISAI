# ISAI user guide

[Widget guide](widgets.md) · [Configure ISAI](configuration.md) · [Themes](themes.md) · [Silent demos](demos.md) · [FAQ](faq.md)

[Project home](../README.md) · [Controls](#controls) · [Languages](#multilingual-lyrics) · [Settings](#settings) · [Privacy](#privacy-and-storage) · [Troubleshooting](#data-and-troubleshooting)

Paths in this guide use the standard Linux defaults. If you set custom XDG
directories, see [where your data lives](dependencies.md#paths). Commands
after installation assume `~/.local/bin` is on your PATH.

## Upgrading from Music Aesthetic

ISAI is the new name for Music Aesthetic. The command is now `isai`.
If you used the installer, run `./uninstall.sh --check` from this checkout
with the same prefix options you used before. Review the affected paths.
If the check passes, run the same command without `--check` to restore
the original desktop files, then [install ISAI](../README.md#install)
with your preferred options. For a desktop setup, use the same Hyprland
and Waybar options as before. If the check reports personal edits, keep
your files and resolve the differences with the saved backup first.

The installer preserves personal data. ISAI uses the existing
`~/.config/music-aesthetic/` and `~/.cache/music-aesthetic/` directories
when their respective `isai` directories are absent. This also applies to
custom XDG paths. Keep using your existing config directory for new themes
and settings. ISAI checks `~/.local/share/isai/lyrics/` first for each
track, then looks in `~/.local/share/music-aesthetic/lyrics/`.
`ISAI_PALETTE` takes precedence over `MUSIC_AESTHETIC_PALETTE`.

For a Python environment you manage yourself, uninstall the old
`music-aesthetic` distribution before installing the ISAI wheel. Both
distributions use the same Python modules. The new wheel includes the old
command as an alias. Update personal scripts to use `isai` and regenerate
[manual desktop snippets](../integrations/README.md#generate-local-snippets)
to use the new window class and Waybar module.

## Choose your Linux setup

Use the terminal app on its own, or add a shortcut to an existing Hyprland
desktop. Waybar, Wallust, CAVA and Spotify are optional. Any MPRIS player
can supply track details. The app follows the default player unless you
select one with `--player`.

| System | Get started |
|---|---|
| Arch Linux | [pacman packages](dependencies.md#arch-linux) |
| Fedora | [dnf packages](dependencies.md#fedora) |
| Ubuntu 24.04 or 26.04 | [apt packages](dependencies.md#ubuntu) |
| JaKooLit or LinuxBeginnings KoolDots | [Check the active desktop configuration](../integrations/README.md#jakoolit-and-kooldots) |

With Python 3.12+ installed, run `./install.sh --packages` to print the suggested
package command for this machine. Review it before running it. Only the
system package manager needs administrator rights. Run the app installer
as your regular desktop user.

Choose one installation mode per prefix. To test before integrating with a
desktop, use `./install.sh --prefix "$HOME/Apps/isai-test"`.
An existing standalone install in the default prefix can use
[manual snippets](../integrations/README.md#generate-local-snippets).

## Install just the app

On Linux with Python 3.12 or newer, extract the source ZIP and run these
commands from its `isai` folder. The first checks prerequisites
without writing files. The second creates a private Python environment.
It leaves Hyprland and Waybar alone.

```sh
./install.sh --standalone --check
./install.sh --standalone
~/.local/bin/isai --check
~/.local/bin/isai --widget --demo
```

The silent demo uses bundled captions and artwork. Press `q` to exit.
For live playback, open Spotify and run
`~/.local/bin/isai --player spotify --widget --no-visualizer`.
Live mode can send track details to lyrics providers and fetch cover images.
See [Privacy and storage](#privacy-and-storage) before starting a live session.

The installer uses uv when available or Python venv and pip. Installing may
download dependencies. For a separate location use `--prefix` with the
same path for installation and removal. A prefix implies standalone mode.

```sh
./install.sh --prefix "$HOME/Apps/isai"
"$HOME/Apps/isai/bin/isai" --version
```

Close the app before removal. Keep the source folder for these commands.

```sh
./uninstall.sh --standalone --check
./uninstall.sh --standalone
# For a custom location, use this instead
./uninstall.sh --prefix "$HOME/Apps/isai"
```

Existing installations are protected from replacement. Installation and
removal preserve personal lyrics, preferences and caches. A prefix moves
the program and its installation record. User data stays under your home
directory. Reinstall to move a virtual environment.

See [dependencies](dependencies.md) for system packages and
[manual setup](#quick-start) to manage your own virtual environment.

## Desktop widget

See the [KoolDots walkthrough](kooldots.md) for the wizard, adding a shortcut
after standalone setup, health checks, monitor placement and rollback.

Try a silent preview in the current terminal with `isai --widget --demo`.
Run `isai --toggle` to open or close a dedicated Kitty window for
live playback. The [Hyprland and Waybar guide](../integrations/README.md) includes
a floating rule, keyboard shortcuts and Wallust setup. Integration is optional.

On an existing Hyprland desktop with Waybar, check the proposed edits using
`./install.sh --waybar --check`. Run `./install.sh --waybar` from the source
directory to install the app, back up and edit the desktop files, and reload
both programs. Replace `--waybar` with `--no-waybar` in both commands for a shortcut only. Read the [installer details](../integrations/README.md) first
if your configuration is generated or uses a custom location. Run
`./uninstall.sh` to restore unchanged configurations.

In the widget, click the playback label to pause or resume, the timeline to
seek, or any footer control to activate it. Seeking requires a known duration
and a player that supports absolute positioning.

[See the stacked layout](screenshots/widget.png). With a cover, the
widget switches to two columns at 86 columns by 22 rows. Smaller windows
stack the cover and text or hide the cover to keep lyrics readable.

The silent demo uses a bundled, AI-generated cover and sample captions.
It runs offline. Press Space to pause or resume, or use `p` and `n`
to step between captions.

## First launch and interface language

On the first interactive launch, choose the interface language, preferred
lyric language, online lookup and widget spectrum. Use ↑ ↓ to move, ← → to
change a value and `/` to search languages. Enter saves and starts the app.
Esc at the welcome screen exits without saving. Player connections, lyric
lookups and audio monitoring wait for confirmation.

Setup suggests Tamil for a Tamil system locale and English otherwise.
The initial defaults allow online song lookups and enable the widget's
CAVA spectrum, which monitors system output. Turn either off in setup.
See [privacy and storage](#privacy-and-storage) for details.

Existing profiles, demos, private sessions and custom configurations skip
the welcome screen. Use `--skip-setup` to skip it once on a new profile.
To revisit the choices without starting playback services, run

```sh
isai --setup
```

Press **i** in the player or open **Settings → Visuals → Interface**.
Use ← → to switch between English and தமிழ். Press Enter to save or Esc to
cancel. Use **/** separately to find lyrics by language name or code.
Changing the interface leaves song text, player metadata and provider names
intact. Command help and diagnostic output remain in English.

தமிழில் பட்டிகளைக் காண **i** அழுத்தி, அம்புக்குறி விசைகளால் **தமிழ்**
என்பதைத் தேர்ந்தெடுத்து **Enter** அழுத்தவும். பாடல் மொழியைத் தேர்ந்தெடுக்க
**/** அழுத்தவும்.

![Tamil first-launch preferences](screenshots/setup-ta.png)

[View the Tamil settings screen](screenshots/tamil-menu.png)

For an existing profile, `--ui-language ta` or `--ui-language en` overrides
`app.ui_language` for the session. In setup, the flag selects the initial
value that Enter will save. Try the Tamil interface with a silent preview
or connect to the Spotify player.

```sh
isai --tamil-demo --widget --ui-language ta
isai --widget --player spotify --ui-language ta --language tamil
```

## Multilingual lyrics

![Multilingual captions in Kitty](screenshots/languages.png)

The shared renderer uses Pango 1.50+, HarfBuzz and Cairo. In Kitty, it
shapes each line, chooses fallback fonts and draws the result as transparent
graphics. This works for scripts outside the settings list when suitable
fonts are installed. Other terminals display native Unicode text and handle
their own shaping. Terminal mode also keeps the text selectable in Kitty.

Run `isai --check` for local sample coverage. To try the silent
preview in Kitty, run one of these commands. Space pauses the preview and
`n` or `p` moves between examples.

```sh
isai --widget --languages-demo
isai --widget --languages-demo --language arabic
```

The preview includes two mixed-script lines and 26 language presets.

| Group | Presets |
| --- | --- |
| South Asia | Tamil, Hindi, Telugu, Malayalam, Kannada, Bengali, Punjabi (Gurmukhi), Marathi, Urdu |
| East and Southeast Asia | Japanese, Korean, Simplified Chinese, Traditional Chinese, Indonesian, Thai, Vietnamese |
| Middle East | Arabic, Persian, Turkish |
| Europe and the Americas | English, Spanish, French, German, Portuguese, Italian, Russian |

Press `/` to search languages or start with
`isai --widget --language tamil`. Auto uses recognized LRC tags
such as `[language:ja]` and `[lang:zh-TW]` to choose regional glyphs. Shared
scripts can be ambiguous. Choose Chinese (SC) for Simplified or Chinese (TC)
for Traditional. A language preference also helps rank provider results
that include lyrics. Use `i` to choose English or Tamil menus independently.
The app does not translate lyrics or guarantee a match.

[See right-to-left highlighting](screenshots/rtl.png),
[the standard view](screenshots/languages-standard.png) or
[the settings menu](screenshots/settings.png).

## Tamil and local lyrics

![Tamil preview with enhanced LRC timing in Kitty](screenshots/tamil.png)

Run `isai --widget --tamil-demo` inside Kitty. Press `n` three
times to see word timing. Press `n` once more to try a longer caption,
then resize the window. Press `l` to cycle through the alternate captions.
Use `isai --tamil-demo` for the standard layout.

Wrapping preserves the original timestamps and avoids splitting a Tamil word
when it can break at a space. Choose the Tamil RAQM option in settings
to try the earlier renderer.

[See a narrow window with a three-line caption](screenshots/tamil-wrapped.png).

Try a timestamped UTF-8 file offline with
`isai --widget --demo --lrc ./sample.lrc`. For live playback,
`--lrc PATH` assigns a file to the first track. To match automatically,
put files in `~/.local/share/isai/lyrics/Artist - Title.lrc`.
Use the player's exact artist and title, replacing any slash with an
underscore. A valid local file takes priority over cached or online lyrics.
With a language selected, the app first looks for the matching tag, such as
`Artist - Title.ta.lrc`, `Artist - Title.ar.lrc` or `Artist - Title.zh-TW.lrc`,
then tries the untagged file. See [the preset list](../config/languages.py)
for exact tags. Explicit `--lrc` files take priority.

Alongside `sample.lrc`, you can supply `sample.romanized.lrc` and
`sample.translation.lrc` with their own timestamps. The app displays the
versions you provide. For a tagged file, keep the tag in the alternate
filename, as in `sample.ta.translation.lrc`. Word highlighting uses enhanced
LRC timestamps.

```text
[00:00.00]<00:00.00>தமிழ் <00:01.20>எழுத்துகள்
```

## Views and motion

![Fullscreen layout with Tamil captions in Kitty](screenshots/fullscreen.png)

Run the following in Kitty with Spotify open. The second command keeps the
spectrum off and hides the cover so you can focus on the current line.

```sh
isai --player spotify --widget --view fullscreen --spectrum-style mirror
isai --player spotify --widget --view minimal --motion off --no-visualizer
```

Press `f` to cycle views. **Auto** uses your usual layout. **Fullscreen**
gives the active lyric more space and puts the cover on the left in wide
windows. It uses the current terminal size and leaves window management
to your desktop. [Minimal](screenshots/minimal.png) shows a single
caption and the timeline. [Compact](screenshots/compact.png) keeps
the controls and up to one neighboring caption on each side.

Press `b` to cycle bars, mirror, dots and wave. These shortcuts affect
the current session. To save your choices, press `s`, then Tab twice to
reach [visual settings](screenshots/visuals-menu.png). Use the arrows
and press Enter to save. Custom config sessions only apply the changes.

| Motion | Behavior |
| --- | --- |
| Cinematic | The gradient moves slowly during playback. Covers crossfade when the next image is ready promptly. |
| Subtle | A still gradient, shorter cover changes and timed lyric transitions. |
| Off | Still artwork and instant lyric changes. Timed words can still change color. |

Use `--motion cinematic`, `--motion subtle` or `--motion off`. In YAML, use
`visuals.view`, `visuals.spectrum` and `visuals.motion`. The spectrum has a
separate switch.

### Backgrounds

Press `B` during playback to cycle backgrounds for the current session.
To save one, use **Settings → Visuals → Background** or the
[theme gallery](#theme-gallery). You can also set `visuals.background` in YAML.

| Mode | Appearance |
| --- | --- |
| `auto` | Default. Uses the album cover where available. Saved palette copies use their own background. |
| [`aurora`](screenshots/aurora.png) | Soft bands of theme color drift along the top and bottom. |
| [`tides`](screenshots/tides.png) | Two overlapping waves move under the lyrics. |
| `solid` | A flat theme background. The album thumbnail stays visible. |

Aurora and Tides work without a cover and use no network data. In Kitty
they move with playback, freeze when paused and stay still with Subtle
or Off motion. High contrast, `--no-artwork`, `artwork.show: false` and
terminals without Kitty graphics disable the backdrop. The colors of
saved palettes also work with both animations.

```sh
isai --player spotify --widget --background aurora --no-visualizer
isai --widget --tamil-demo --language tamil --background tides
```

## Live spectrum

Install CAVA with PulseAudio support (`sudo apt install cava` on Ubuntu).
The widget uses CAVA to monitor the **default audio output** through
PipeWire's PulseAudio service or PulseAudio. The 32 frequency bands reflect
all apps on that output, even when the current player is paused. The app reads
levels only and saves no audio. The silent demo uses simulated bars and never
starts CAVA.

Press `v` to stop or start monitoring. Launch with `--no-visualizer` or set
`visualizer: false` under `app` to start the widget without monitoring.
For the standard lyrics view, opt in with `isai --visualizer`.
If CAVA is unavailable the rest of the interface still works.

## Quick start

Use Python 3.12 or newer. Install the [system packages](dependencies.md#linux-tools-and-libraries) for your distribution. For a development environment, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
isai --check
isai
```

Start a track in your player. The app listens for MPRIS changes on the
session bus and checks playback position once a second. Use `--playerctl`
to force the command-line backend, which also serves as the fallback if
the bus connection fails. Waybar uses `playerctl --follow`. The app includes
no audio player or bundled music.

### Follow one player

If you also have a video open, run this in Kitty to keep lyrics and
playback controls on Spotify and leave audio monitoring off.

```sh
isai --player spotify --widget --view fullscreen --no-visualizer
```

Use `playerctl -l` to find another player name. The name is case-sensitive.
A base name such as `vlc` also matches `vlc.instance123`. Specify the full
instance to distinguish multiple copies. If the selected player closes,
the app waits for it to return. Both the native backend and `--playerctl`
use the selection. The spectrum still measures the whole output when enabled.

To save the choice for the terminal and widget, set `player: spotify` under
`app` in your config and reopen the app. Use `--player auto` to temporarily
restore automatic selection. Existing Waybar buttons run separate commands.
See the [desktop guide](../integrations/README.md#waybar) to target them too.

### Controls

| Key | Action |
| --- | --- |
| `q` or Esc | Quit |
| `i` | Select the interface language |
| `?` | Open or close keyboard help |
| `c` | Toggle high contrast |
| Space | Play or pause |
| `p` / `n` | Previous or next track (previous or next caption in demo mode) |
| `v` | Toggle spectrum |
| `b` | Cycle spectrum style |
| `f` | Cycle view |
| `s` | Open settings |
| `o` | Open privacy and provider settings |
| `/` | Find a language by name or code |
| `m` | Choose another lyric match or local version |
| `l` | Cycle original, romanized and translated local versions |
| `+` / `-` / `0` | Show lyrics 100 ms later / earlier / use default delay |
| `g` | Compare themes and manage favorites |
| `B` | Cycle backgrounds |
| `t` | Cycle themes |
| `e` | Open the palette editor |
| `r` | Reload theme, visual, lyric and privacy settings |

Try `isai --theme nord --fps 30` or `isai --no-artwork`.
The latter disables cover and backdrop requests. Lyric shaping stays available.

## Timing and alternative matches

Press `+` or `-` during playback to move lyrics later or earlier in 100 ms
steps. The app remembers the delay for this track and duration under
`~/.config/isai/timing/`. Press `0` to remove the override.
These keys leave playback untouched. Demo, private and custom config sessions
keep per-song changes in memory only.

Press `m` to switch versions. When online with providers enabled, choose **Search providers**
to request other matches from the configured services. Use the arrows
and Enter, or click a result. Esc cancels. The existing lyrics stay active
until the selection loads. A valid choice replaces the cached entry for
that language when caching is enabled. Local files still take priority
on the next load. Offline demos only show available local versions.

Kitty scrolls between adjacent captions and fades in each timed word when
enhanced LRC markers exist. Ordinary LRC files keep line timing. The dots
and seconds before a caption indicate a long gap in the timestamps.
They can also appear during sustained vocals. Pausing freezes the countdown
and seeking recalculates it.

## Accessibility

Press `c` during playback to switch to [high contrast](screenshots/contrast.png).
It uses a solid black backdrop, white text and yellow highlights. The cover
stays visible where space allows. Press `c` again to restore the theme.
Use `--contrast high` at launch or set `visuals.contrast` to `high` or `normal`.
For still lyrics and artwork with the spectrum off, run

```sh
isai --player spotify --widget --contrast high --motion off --no-visualizer
```

Press `?` during playback or from a settings row to open
[the shortcut guide](screenshots/shortcuts.png). Use the arrows,
Page Up, Page Down, Home or End to scroll. Press Esc to return.
Playback keys are inactive while the guide is open.

In small windows, smart wrapping can split an oversized word between
graphemes. Wrapped lines retain their original timing and reading direction.
Very short windows prioritize the caption and use single-row text where
space is limited. Font coverage and terminal shaping still matter.

## Settings

Press `s`, then choose **1 General**, **2 Lyrics**, **3 Visuals** or **4 Privacy**.
Click a tab or use Tab and Shift+Tab to move between sections.
Page Down and Page Up also switch sections. Home and End go to the
first and last settings. In [narrow windows](screenshots/settings-tiny.png)
the focused value gets its own line. High contrast is under Visuals.
Changes stay in the draft until Enter. Esc cancels.

**Quick language change** — press `/` during playback, type `ta`, `Tamil` or
`தமிழ்`, and press Enter. Press `*` or click a star in the list to pin or unpin a language. Enter saves the choice and the pins. You can
also click a result. Esc cancels. The check mark identifies your current
choice. Use Home or End to jump to either end, the arrows or mouse wheel to
browse, Backspace to edit, and Ctrl+U to clear the search.

![Language search and lyric preview](screenshots/language-picker.png)

Inside settings, press `/` from any row, click Language or press Space on
the Language row. Enter chooses a result and returns to settings. Press
Enter again to save the draft, or Esc to discard it. The custom config
behavior below applies to both shortcuts.

Press `s` to preview language, renderer, font, size and weight. You can also
adjust spacing, wrapping, local lyric version, theme, accent, word timing,
delay and animation speed. Use the arrows or `hjkl`. Esc discards
edits. Enter saves the displayed settings to
`~/.config/isai/preferences.yaml`. These values override
`config.yaml`. Move the preferences file aside to reset them. With a
custom `--config PATH`, menu edits apply only to the running session.
Set **Default delay** for all songs without a timing override. Pinned
languages also accept a list in YAML, e.g. `language.favorites` with
`[tamil, english]`.

- **Direction** defaults to Auto. Pango uses the first strong letter to
  determine reading order and keeps that direction when a line wraps.
  Select Left to right or Right to left to override it. Timed words follow
  the original text order, including mixed-script lines and numbers.
- **Smart** wraps the active line up to three rows of text. **Fit one line**
  scales it down. Very long lines and unbroken words may still shrink.
- **Local version** selects Original, Romanized or Translation when the
  matching file is available. Missing variants fall back to the original.
- **Auto** uses Pango when available in Kitty. **Pango** falls back to native
  text. **Tamil RAQM** keeps the previous Tamil-only graphics path.
- The size key is now `app.lyric_scale`. Existing `app.tamil_scale` values
  still load. See the example YAML for all supported language names.

```sh
mkdir -p ~/.config/isai
cp -n config/config.yaml ~/.config/isai/config.yaml
```

Edit the copy, or pass a different file with `--config PATH`. See
[the example](../config/config.yaml) for all options. Press `r` to reload the privacy switches, provider order and cache switch. Restart after changing provider timeout, cache lifetime, artwork processing or frame rate.

## Themes and live previews

### Theme gallery

Press `g` during playback or in Settings. The gallery compares local
themes with a sample in your selected language. It shows one column
in a narrow window and up to [three columns](screenshots/gallery-wide.png)
in a wide terminal. A check mark identifies the current selection.
Invalid local files are skipped.

![Theme gallery with four Tamil previews and an Aurora background](screenshots/gallery.png)

| In the gallery | Action |
| --- | --- |
| Arrow keys or click | Focus a preview |
| Page Up / Page Down | Move by a page |
| Home / End | Jump to the first or last theme |
| `*`, Space or click a star | Add or remove a favorite |
| `f` | Switch between all themes and favorites |
| `b` / `B` | Next / previous background |
| Enter / Esc | Confirm / discard the draft |

Saved favorites appear first when you reopen the gallery. You can also
set `theme.favorites` in YAML, for example `[nord, dracula]`. Opening the
gallery from Settings requires a second Enter in Settings to save.
Private sessions and custom config sessions keep choices in memory.

### Palette editor

Press `e` during playback to make a copy of the current theme. The editor
previews a caption in your selected language, the line highlight and the
timeline. Use ↑ and ↓ to choose one of ten colors. Use ← and → to browse
swatches, or click a swatch. The controls keep their own colors so you can
recover from low contrast.

![Palette editor previewing a Tamil caption](screenshots/palette.png)

| In the editor | Action |
| --- | --- |
| `e`, Space or `#` | Enter six hex digits, then press Enter to confirm |
| `n` | Type a name for your copy, then press Enter |
| `r` / `R` | Reset this color / all colors |
| Enter | Save and select a new copy |
| Esc | Cancel text input or discard the draft |

From Settings, click **Palette** or press `e`. Enter returns your changes
to Settings. Press Enter there to save them or Esc to discard them.
Private sessions and custom `--config` sessions keep edits in memory.

In Auto mode, saved copies keep their background and accent when the cover
changes. Cover thumbnails remain visible. High contrast takes precedence
during playback. Press `c` outside the editor to switch it off.

### Share a theme

From the source folder, try the included [Lagoon theme](../examples/lagoon.yaml)
in a silent Tamil preview.

```sh
isai --import-theme examples/lagoon.yaml
isai --theme lagoon --tamil-demo --widget --language tamil
isai --list-themes
isai --theme lagoon --export-theme my-colors.yaml
```

Import creates a new file in `~/.config/isai/themes/` and leaves
your selection unchanged. Use `--as ocean` to supply a different name.
Start with an ASCII letter or digit and use up to 40 letters, digits,
hyphens or underscores. Built-in and existing names are reserved.

Export writes a new YAML file with resolved colors, animation settings and
progress bar style. Without `--theme` it reads the configured selection.
A Wallust export captures the current colors so recipients can use it
without Wallust. Files must be UTF-8 YAML up to 32 KiB. Quote hex colors
and use only the supported keys. Import and export refuse to replace files.

### Hand-written themes and cover colors

By default, the app samples the cover once for a highlight color. Neutral
covers fall back to the theme. Set `artwork.adaptive: false` in the artwork
section to use theme colors, or set `theme.accent` for a specific highlight.
The default cover resolution is 384 pixels. If you have an older configuration
with `artwork.size` set to 120, increase it for sharper artwork.

Choose spotify, apple-music, catppuccin, tokyo-night, gruvbox, nord, dracula
or minimal. Create `~/.config/isai/themes/ocean.yaml` and run
`isai --theme ocean` to try a custom theme based on spotify.

```yaml
accent: "#75DFD0"
palette:
  background: "#101D2D"
  text: "#F5F8FF"
anim:
  slide_ms: 300  # widget transition duration, 0 for instant changes
  fade_ms: 350
  pulse_ms: 2000
```

## Privacy and storage

For a live Spotify session using only local files and previously cached lyrics, run

```sh
isai --player spotify --widget --offline --no-visualizer
```

**Offline** blocks provider searches, downloads and remote covers. Local
`file://` covers still work. ISAI continues to follow your player
over local MPRIS or playerctl. Spotify controls its own internet connection.
Use the flag at launch to prevent even the first lookup. Switching later
cannot recall requests already sent. Loaded lyrics and covers can stay in memory.

**Private** adds stronger session restrictions. Run
`isai --player spotify --widget --private` to use only local lyrics,
skip the lyric cache and disable app file logs, crash reports and spectrum
capture. Existing settings are read. Settings changes and song delays last
only for the session. Use `--lrc PATH` to supply a file for the first track.
The silent demos are always offline and simulate the spectrum.

### Choose providers

Press `o` or `s` then `4`. Select a row with ↑ or ↓. Space or ← and → toggle
it. On a provider row, `+` moves the provider earlier and `-` moves it later.
The number shows priority when online. Enter applies changes and Esc cancels.
The preview shows which sources can be used. A missing lyric is retried
when its sources change. Command-line restrictions stay in effect on reload.

![Privacy settings in the offline demo](screenshots/privacy.png)

```sh
isai --list-providers
isai --player spotify --providers lrclib,kugou --no-cache
isai --providers none --check
```

To save offline mode in YAML, set `privacy.offline` to true. Saved menu
preferences take precedence over the corresponding config keys.

| Feature | Default behavior | What you can change |
| --- | --- | --- |
| Lyrics | After checking local files and the cache, the app tries LRCLIB, Kugou, NetEase, QQ and Musixmatch in order. Requests can include the title, artist and duration. | Set `providers.order` to a shorter list, such as `[lrclib]`. Use `[]` or `--providers none` to disable all lyric services. Choosing **Search providers** can query the whole list even with local lyrics. |
| Artwork | In graphics mode the app can fetch the cover from the URL supplied by your player. | Set `privacy.remote_artwork` to false for local covers only. Use `--no-artwork` to hide all covers. |
| Spectrum | The live widget can use CAVA to monitor the default audio output, including other apps. | Start with `--no-visualizer` or set `app.visualizer` to false. Pressing `v` toggles monitoring. |
| Lyric cache | Provider results are stored under `~/.cache/isai/` by language. Entries expire after 30 days by default and are removed when next read. | Set `cache.enabled` to false to skip cache reads and writes. Existing files remain. |

When online, a missing or invalid automatic LRC file can trigger provider lookup. For a
local-only preview, use `isai --demo --lrc ./sample.lrc`.
If you use a Musixmatch key, set `MUSIXMATCH_API_KEY` in the environment.

### Inspect and clean the lyric cache

```sh
isai --cache-info
isai --prune-cache
isai --clear-cache --language tamil
```

These commands leave files untouched. Add `--yes` to a prune or clear
command to apply it. Without `--language`, all known language folders
are included. Prune removes expired entries based on `cache.ttl_days`.
Clear removes all recognized lyric cache files in scope, including broken
entries. Both skip symlinks, personal LRC files, timing overrides and logs.
Close running widgets first to avoid repopulating the cache during cleanup.

Logs and crash reports under `~/.cache/isai/logs/` can contain
private details. Review them before sharing. Upgrading leaves older logs in
place. Preferences and per-song timing overrides live separately under
`~/.config/isai/`. Uninstalling preserves these files and the cache.

## Data and troubleshooting

- **Waiting for a player** — Run `playerctl -l`, `playerctl status` and
  `playerctl position` in the same desktop session. The native backend keeps
  the first MPRIS player it discovers until it disconnects in Auto mode. If multiple
  players are open, use `--player NAME` to select one.
- **Missing lyrics** — Only timestamped lyrics work. Providers can lack a
  match, rate-limit requests or change their endpoints. The language setting
  favors matching scripts in LRCLIB results. It does not translate text.
- **Missing artwork** — Use Kitty directly and check that the track has a
  cover. Small windows hide the thumbnail to leave space for lyrics.
- **Diagnostics** — `--check` validates local settings and dependencies.
  It checks demo files and reports optional tools as warnings. Add
  `--playerctl`, `--waybar` or `--toggle` to check the corresponding
  required executable. It does not contact providers or verify playback. Use `--verbose` for debug
  logs in `~/.cache/isai/logs/app.log`.

## Development

See [CONTRIBUTING.md](../CONTRIBUTING.md) for checks and regression tests.
The diagrams in `docs/` are early design notes. See the [roadmap](roadmap.md) for current priorities. The current implementation starts in [main.py](../main.py).

[MIT license](../LICENSE). Third-party services, lyrics and artwork remain
subject to their respective terms.
