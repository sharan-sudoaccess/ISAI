# Use the ISAI widget

[Home](../README.md) · [Watch the widget](../assets/demos/widget.gif) · [Desktop installation](../integrations/README.md)

## Open your first widget

Install Kitty and ISAI, then open a terminal. If the command is missing,
replace `isai` with `~/.local/bin/isai`. Try the silent widget first.

```sh
isai --toggle --demo
```

Repeat to close it. Start a song in Spotify and run

```sh
isai --toggle --player spotify --no-visualizer
```

A toggle reaches the existing widget on this display first. To switch
players or options, close the current widget and run the new command.
Closing the widget leaves the player running.

![Stacked Kitty widget with artwork and a progress bar](screenshots/widget.png)

Use `isai --open` to leave an existing window open. The
[desktop guide](kooldots.md#placement-and-fullscreen) explains fullscreen
protection, idle timeout, saving a position and pinning across workspaces.

## Pick a layout

In v0.26.0, `isai --player spotify --no-visualizer` opens
the responsive player in your terminal. Press **f** to cycle views.
Use `--view lyrics` for the original centered lyrics. The
[layout demo](../assets/demos/layouts.gif) shows the four player layouts.

| View | Best for |
| --- | --- |
| Auto | A resizable window. With artwork, the layout splits at 86 columns and 22 rows. |
| Fullscreen | Reading from across the room. Maximize Kitty to fill the monitor. |
| Minimal | A single line and timeline with no cover. |
| Compact | Keeping the controls and a little context in a smaller window. |
| Lyrics | Centered lyrics with a small cover and progress bar. |

To start with a particular layout, use `isai --widget --view compact`.
To save it, open **s → 3 Visuals**, change the view and press **Enter**.

![Wide player with album artwork and Tamil demo captions](screenshots/player-wide.png)

## Control playback

Click the playback label or press **Space** to pause. Click the timeline
to seek when the player supports it. Use **p** and **n** for tracks during
playback or lines in a demo. **q** closes ISAI. **?** shows more controls.

## Desktop shortcuts

A standalone installation supports the Kitty widget. For floating rules,
**Super + Alt + M** and a Waybar song title, choose the
[desktop installer](../integrations/README.md#install-and-activate) on a fresh
install. On an existing standalone installation,
[export snippets](../integrations/README.md#generate-local-snippets) and
merge the ones you want. Check for conflicting shortcuts first.

Use [Spotify-specific snippets](../integrations/README.md#waybar) to
keep the widget and Waybar controls on the same player. The spectrum
measures every app on the default output. Disable it with **v**.

If the window does not appear, run `isai --toggle --check` and then try
`isai --widget --demo` in Kitty. See the [FAQ](faq.md) for more help.
