# ISAI changelog

[Release downloads](https://github.com/sharan-sudoaccess/ISAI/releases) · [Roadmap](docs/roadmap.md)

## 0.27.1 preview

- System packages include the directories Pango needs to load its Python
  bindings. Regular users can render shaped text without write access to the
  installation directory.
- The widget now accepts toggle requests during first-run setup. Toggling
  closes setup without saving, and repeated `--open` requests keep one window.
- Native package builds check Pango availability under an unprivileged account.

## 0.27.0 preview

- Added [shared installation](docs/system-install.md) under `/usr/local` and native packages for Arch Linux, Fedora 44 and Ubuntu 24.04 and 26.04.
- Keep Wallust colors when album artwork changes. Each account follows its own palette.

## 0.26.0 preview

- The default player now shows album art, lyrics, a clickable timeline and playback controls. Wide windows use two columns when a cover is available.
- Choose `--view lyrics` to restore the original centered layout or press **f** to cycle views.
- Improved title sizing and word highlighting when track details and lyrics share a row.
- Fixed tiled previews on Hyprland desktops with a managed Music Aesthetic floating rule.

## 0.25.0 preview

- Added a guided installer, `isai doctor`, standalone integration, removal
  previews and [KoolDots setup](docs/kooldots.md) with optional Waybar and Rofi.
- Added fullscreen checks, monitor-relative placement, `--open`, idle close
  and an optional XDG startup example.
- Reduced [paused widget CPU use](docs/performance.md) and skipped hidden repaints.
- Extended package checks to Debian and openSUSE and added a Nix development shell.

- Added a multilingual README, an eight-language [example](examples/world.lrc),
  a waveform logo and seven [silent demos](docs/demos.md).
- Added dedicated widget, configuration and theme guides, an FAQ,
  contributor guidelines for community conduct and private security reporting.

## [0.20.0](https://github.com/sharan-sudoaccess/ISAI/releases/tag/v0.20.0) · 25 December 2026

- Renamed Music Aesthetic to ISAI. Use the `isai` command.
- Preserved access to older profiles and local lyrics and recognized
  previous desktop installation records. See the [upgrade instructions](docs/guide.md#upgrading-from-music-aesthetic).

## [0.19.0](https://github.com/sharan-sudoaccess/ISAI/releases/tag/v0.19.0) · 25 December 2026

- First public release as Music Aesthetic with MPRIS playback tracking,
  timed captions, 26 lyric presets and a Kitty widget.
- Included a standalone installer and optional Hyprland and Waybar integration.
