# Hyprland desktop integration

The widget uses a dedicated Kitty window with class `isai`.
The toggle sends a quit request to the widget on the current Wayland display.
It leaves ordinary Kitty windows alone. Only one widget runs per user and display.

## Choose an installation

For a terminal-only installation use `./install.sh --standalone` or
`./install.sh --prefix "$HOME/Apps/isai"`. These modes skip
desktop configuration and reloads. See [standalone setup](../docs/guide.md#install-just-the-app).

For desktop integration, run `./install.sh --check` first. It inspects the
tools, target paths and Waybar module list without creating files. Run
it with the same path options as your installation. It does not build the
environment or validate the full compositor configuration.

## JaKooLit and KoolDots

With a detected `user_keybinds.lua`, the default install adds a shortcut and
floating rule only. Use `--waybar` to include the bar. Other layouts keep the
combined default. The [KoolDots walkthrough](../docs/kooldots.md) explains the wizard,
`isai integrate`, optional Rofi menu and saved monitor placement.

The installer detects files on disk, independent of the distribution name.
Choose the same Hyprland version and dotfiles branch that already work for
your desktop. For Ubuntu, check the [distribution-specific branches](https://github.com/LinuxBeginnings/Ubuntu-Hyprland).
Use an existing setup. Installing this app never requires replacing your dots.

| Layout | Persistent shortcut file | Waybar directory |
|---|---|---|
| [LinuxBeginnings KoolDots](https://github.com/LinuxBeginnings/Hyprland-Dots/blob/main/config/hypr/lua/user_overrides.lua) | `hypr/UserConfigs/user_keybinds.lua` when loaded by the Lua override module | [`hypr/waybar`](https://github.com/LinuxBeginnings/Hyprland-Dots/blob/main/config/hypr/scripts/WaybarLayout.sh) |
| [JaKooLit Hyprlang](https://github.com/JaKooLit/Hyprland-Dots/blob/main/config/hypr/hyprland.conf) | `hypr/UserConfigs/UserKeybinds.conf` when sourced by the entry point | `waybar` |
| Other Hyprland desktops | Active `hypr/hyprland.lua` or `hypr/hyprland.conf` | Existing Waybar directory |

Paths are relative to `XDG_CONFIG_HOME` or `~/.config`. The automatic setup
recognizes `config`, `config.jsonc` and `config.json` and follows layout and
style symlinks. Review the resolved paths printed by `--check`, especially
if you use multiple monitor profiles. Only the selected layout and style
are edited. Switching layouts can hide the module. If both Hyprland entry
points exist, specify the active one with `--hypr-config PATH`.

**Super + Alt + M** toggles the widget. Check your personal keybindings for
conflicts before installation. Automatic integration in KoolDots'
`user_keybinds.lua` leaves **Super + Alt + P** free for its [keyboard
passthrough submap](https://github.com/LinuxBeginnings/Hyprland-Dots/blob/main/config/hypr/configs/system_keybinds.lua).
The legacy snippet adds only the toggle. Set floating rules using your
compositor's own syntax.

## Install and activate

Run the [package checks](../docs/dependencies.md#linux-tools-and-libraries)
first. Use a regular user account and keep the source folder for removal.
Choose one of the following modes. The first command of each pair previews
the target paths without modifying files.

```sh
# Hyprland shortcut and Waybar module
./install.sh --waybar --check
./install.sh --waybar
```

```sh
# Hyprland shortcut without Waybar
./install.sh --no-waybar --check
./install.sh --no-waybar
```

Use `--lua-host PATH` for an alternate persistent Lua include target.
`--hypr-config PATH` selects the root for validation. Use `--layout PATH`
and `--style PATH` to choose custom Waybar files. For example, to preview
a specific Lua desktop and its active layout, run

```sh
config="${XDG_CONFIG_HOME:-$HOME/.config}"
./install.sh --check --hypr-config "$config/hypr/hyprland.lua" \
  --layout "$config/hypr/waybar/config" --style "$config/hypr/waybar/style.css"
```

The installer creates a private environment under `~/.local/share/isai`
and a launcher at `~/.local/bin/isai`. Waybar integration needs
an editable layout with a `modules-right` array and a stylesheet. If those
are absent use `--no-waybar` or merge the module manually.

Use `--no-reload` on installation or removal to defer activation. Files are
still edited and validated. Automatic integration requires a compositor
that accepts the active format and supports `Hyprland --verify-config`.
A newer Lua-only compositor cannot validate old Hyprlang. If validation
is unavailable or you manage a read-only desktop, install with
`--standalone` and use the manual export below.

Pass `--wheel /path/to/isai-VERSION-py3-none-any.whl` to use a local
build. Python dependencies must still be available to uv or pip. The wheel,
source archive and installed environments are separate. Use a wheel made
from the same release as these scripts.

Originals are backed up under `~/.local/state/isai/`. Hyprland
is validated before and after editing. An active session reloads Hyprland
and, when integrated, the current user's Waybar instances. Close the widget and run
`./uninstall.sh` from the source folder to restore the originals and remove
the private installation. For installations made with v0.14 or newer, generated snippets are checked alongside the selected host files. If edited since installation, the script stops to
protect your changes. Compare the original and installed copies in the backup
before reverting local edits. The backup and user cache are retained.

The following sections describe manual setup as an alternative to the installer.

## Try it first

From the project root after installation, run

```sh
~/.local/bin/isai --toggle --demo
~/.local/bin/isai --toggle
```

The first command opens the silent preview. The second closes it. Omit
`--demo` on launch to follow the default MPRIS player. Use `--widget` in
place of `--toggle` to run directly in an existing terminal.

## Generate local snippets

Run the following from the project root with your installed command.

```sh
~/.local/bin/isai --export-desktop dist/desktop
```

This creates a new directory containing Lua, legacy Hyprlang, JSON and CSS with absolute paths
to your installation. Choose another directory if it already exists. Regenerate
after moving the project or virtual environment. Use the portable examples
in this directory instead if `isai` is on the desktop session PATH.

## Legacy Hyprland

For a desktop still using [Hyprlang bindings](https://wiki.hypr.land/0.53.0/Configuring/Binds/),
copy the generated `isai.conf` into your Hyprland directory.
Include it once in a sourced user file, for example
`source = ~/.config/hypr/isai.conf`. Remove this line to undo it.
Use one format only.

## Hyprland Lua

Copy the generated `isai.lua` to `~/.config/hypr/isai.lua`.
Check the bindings for conflicts. On KoolDots remove the pin binding from the manual example. Load the file once from your personal Lua
configuration, for example in `~/.config/hypr/hyprland.lua`.

```lua
dofile(os.getenv("HOME") .. "/.config/hypr/isai.lua")
```

Check the config with `Hyprland --verify-config -c "$HOME/.config/hypr/hyprland.lua"`.
After reloading, open a new widget with **Super + Alt + M**. It opens with
a pop-in animation near the top right. The rule uses 36% of monitor width
and 56% of its height. Adjust the 44-pixel top offset for a taller bar. **Super + Alt + P** pins or unpins that widget across
workspaces. Remove the dofile line to undo the integration.

## Waybar

Automatic setup adds a static lyrics button when the selected bar directly
lists `mpris` or `custom/playerctl`. The manual snippets below provide the
full track module. Check your current modules before adding another title.

To keep Waybar, its mouse controls and the widget on one player, generate
a fresh set of snippets before following the manual steps below.

```sh
isai --player spotify --export-desktop dist/desktop-spotify
```

The export writes to a new directory only. Use the resulting JSON, Lua
and CSS together. The JSON passes the target to `--waybar`, both toggle
commands and the separate playerctl actions for right-click and scrolling.
The terminal setting `app.player` alone does not change Waybar's player.
The optional CAVA spectrum reflects all sound on the default output.

Merge the generated `waybar.json` module into the active JSON or JSONC config.
Add `"custom/isai"` to one modules list. Optionally append the
contents of `waybar.css` to your stylesheet, then restart Waybar.

The `--waybar` command streams JSON from `playerctl --follow`. Leave the
module interval unset. The CSS classes are `playing`, `paused` and `idle`.
The artist and title appear on the bar, and the album appears in the tooltip.

| Gesture | Action |
| --- | --- |
| Left-click | Open or close lyrics |
| Middle-click | Toggle spectrum, opening the widget if needed |
| Right-click | Play or pause the default player |
| Scroll up / down | Next / previous track |

Right-click and scrolling affect the real player even during a silent preview.
To undo, remove the module from the list and delete its JSON and CSS entries.

## Wallust

For a fresh profile the widget detects either
`hypr/UserConfigs/kitty-themes/01-Wallust.conf` on KoolDots or
`kitty/kitty-themes/01-Wallust.conf` on classic setups under your config root. Set
`ISAI_PALETTE` to another generated Kitty palette if needed.
For a configured installation use `--theme wallust` or set `theme.name`
to `wallust`. The app checks for changes every second and retains the last
working palette while the file is being rewritten. Use `--theme nord` with `artwork.adaptive` set to false for a
fixed palette. No wallpaper, bar or compositor settings are changed by the app.
