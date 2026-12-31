# Floating lyrics on Hyprland

[Home](../README.md) · [KoolDots setup](kooldots.md) · [Desktop configuration](../integrations/README.md) · [Compatibility](compatibility.md)

Keep your editor or browser in its tile while ISAI displays the current line
in a separate Kitty window. A Hyprland rule places the widget in the upper
right. The Waybar button and keyboard shortcut are optional.

![ISAI showing the silent After Hours preview beside the Waybar Lyrics button on Hyprland](screenshots/hyprland-floating.png)

[Watch the button open and close the widget](../assets/demos/widget-toggle.gif)

## Try it without music

[Install ISAI](../README.md#install) and Kitty. Run this command twice,
once to open the silent preview and once to close it.

```sh
isai --toggle --demo --no-visualizer
```

If Kitty opens in a tile, the floating rule has not taken effect yet.
The preview works without Spotify or a lyrics service.

## Choose one setup

| Current installation | Next step |
| --- | --- |
| New install from the source folder | Preview with `./install.sh --wizard --check`, then run `./install.sh --wizard`. |
| Default standalone install in your home directory | Follow the [KoolDots steps](kooldots.md) or use the commands below. |
| Shared package, custom prefix or manual setup | Follow the [manual integration guide](../integrations/README.md#generate-local-snippets). Use `isai --export-desktop ./isai-desktop` to generate files in a new folder. |

For an existing default standalone install, review the proposed changes
before applying them. Omit `--waybar` from both commands for a shortcut only.

```sh
isai doctor
isai integrate --check --waybar
isai integrate --apply --waybar
```

Check for shortcut conflicts first. If your dots already launch ISAI,
keep one binding and one matching window rule. See the [Lua rule](../integrations/isai.lua)
or [legacy Hyprlang example](../integrations/isai.conf) for the syntax your desktop uses.

## Open lyrics from Waybar

![A custom Waybar button labeled Lyrics](screenshots/hyprland-waybar.png)

**Super + Alt + M** toggles the window after setup. With a player running,
try `isai --toggle --player spotify --no-visualizer` to target Spotify directly.
Closing the widget leaves playback alone.

For a manual button like the one shown above, merge this entry into your
active Waybar configuration, add `"custom/lyrics"` to a visible module list
and reload Waybar. The screenshot uses a custom stylesheet and a demo launcher.
This example follows your active player.

```json
{
  "custom/lyrics": {
    "format": "♫   Lyrics",
    "tooltip-format": "Toggle synced lyrics",
    "on-click": "isai --toggle --no-visualizer"
  }
}
```

If you want track details and playback controls, use the
[full Waybar module](../integrations/waybar.json) instead.

## Follow Wallust colors

| Dark palette | Light palette |
| --- | --- |
| ![Peach text on charcoal](screenshots/wallust-dark.png) | ![Violet text on pale gray](screenshots/wallust-light.png) |

[Watch the palette change in place](../assets/demos/wallust-theme.gif).
These captures show the same paused demo. Wallust generated both palettes
from the bundled artwork. The light template maps Kitty color 14 to Wallust
color 1 for a darker highlight.

Start with the widget closed and a [generated Kitty palette](../integrations/README.md#wallust).

```sh
isai --toggle --demo --theme wallust --no-visualizer
```

Regenerate the palette with your usual wallpaper tool. ISAI checks for changes
every second. For a custom file, set `ISAI_PALETTE` to its absolute path
in the environment that launches ISAI. To force Wallust from the button,
append `--theme wallust` to its command.

## If the window still tiles

With the widget open, run `hyprctl clients` and look for class `isai`.
Check `hyprctl configerrors` and confirm your active configuration loads
the matching rule. If only the button fails, check that Waybar can find
`isai` and `kitty` on its session PATH.

For manual removal, delete only the entries you added and reload the affected
programs. For managed setups, follow the [removal guide](kooldots.md).
