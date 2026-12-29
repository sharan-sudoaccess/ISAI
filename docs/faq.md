# Frequently asked questions

[Home](../README.md) · [User guide](guide.md) · [Get help](../SUPPORT.md)

### Can I try it without a music account?

Yes. Run `isai --widget --demo` for a silent preview. For live lyrics,
start playback in an MPRIS player such as VLC or Spotify on your Linux desktop.

### Do I need Kitty, Hyprland or Waybar?

The standard terminal view works without them. Kitty enables artwork,
shaped captions and the dedicated window. Hyprland shortcuts and Waybar
controls are optional. See [widgets](widgets.md).

### Why is ISAI following my browser?

Run `playerctl -l` and use the exact player name with `--player`.
For example, use `isai --widget --player spotify --no-visualizer`.
If the player closes, ISAI waits for it to return.

### Can I use local lyrics offline?

Yes. Put a timed file named `Artist - Title.lrc` in
`~/.local/share/isai/lyrics/`. Use `isai --widget --private` for local
lyrics only. Use `--offline` if cached matches are also welcome.
[File naming and variants](guide.md#tamil-and-local-lyrics)

### Does selecting a language translate the song?

The preference helps choose available lyrics. Supply a separately timed
translation or romanization, then press **l** to switch. ISAI has
26 lyric presets. Menus currently support English and Tamil.

### Why are some words missing or out of sync?

Run `isai --check` for font coverage. Install the appropriate
[font packages](dependencies.md#linux-tools-and-libraries) and reopen Kitty.
For a different recording, press **m** to find another match. Press
**+** to delay lyrics or **-** to advance them. Word highlighting
requires word timestamps.

### Why does the spectrum react to other apps?

CAVA measures the default output. Selecting a player controls metadata
and playback. Use **v** or launch with `--no-visualizer` to stop monitoring.

### How do I undo an installation?

Close ISAI, then use the same source folder and prefix. For a standalone
installation, run `./uninstall.sh --standalone --check`. For desktop integration
use `./uninstall.sh --check`. Review the paths before repeating without
`--check`. Preserve local edits if the installer reports a changed file.
[Removal and rollback](../integrations/README.md#install-and-activate)
