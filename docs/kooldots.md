# Add lyrics to KoolDots

[Home](../README.md) · [Widget controls](widgets.md) · [Other Hyprland layouts](../integrations/README.md)

ISAI is an independent project. You can try it without changing your dots.
These steps use the v0.26.0 preview or a checkout of this branch. Keep
the source folder for recovery. Use your existing compositor and bar.

## Shared computers

An administrator can [install ISAI once](system-install.md) for all users.
If `command -v isai` already points to the shared launcher, skip the standalone
installation and use the KoolDots shortcut example or manual snippets.

## Try it first

From the extracted source directory, run the package hint and review
[dependencies](dependencies.md). The hint prints a command for your distribution.

```sh
./install.sh --packages
./install.sh --standalone --check
./install.sh --standalone
~/.local/bin/isai doctor
~/.local/bin/isai --widget --demo
```

Press **q** to exit. Put `~/.local/bin` on your PATH for the shorter
commands below. For a live Spotify session, run
`isai --open --player spotify --no-visualizer`. Close the widget with
`isai --toggle`. The current-terminal demo needs no Spotify session.

## Choose the desktop change

For a **new installation** you can instead use `./install.sh --wizard --check`
to preview the three choices. Repeat with `./install.sh --wizard` to install.
With the detected KoolDots `user_keybinds.lua`, plain `./install.sh` adds
the shortcut and window rule only. Other layouts still default to Waybar.
Use explicit options when scripting an installation.

For an **existing default standalone installation**, inspect the changes
and then apply them once.

```sh
isai integrate --check
isai integrate --apply
```

- Include `--waybar` on **both** commands if you want a bar button. Choose
  before applying. Repeating integration on a managed desktop is refused.
- Use `--no-reload` to skip the installer's reload calls. Config files still
  change when you apply and file watchers may notice them.
- `isai integrate` prompts in a terminal. With redirected input it previews
  unless you specify `--apply`. A custom prefix or pip installation can use
  [manual snippets](../integrations/README.md#generate-local-snippets).
- The installer uses the personal Lua binding helper when available and leaves
  **Super + Alt + P** for passthrough. **Super + Alt + M** toggles the widget.
  It checks simple literal bindings in the entry point, shortcut host and
  system keybinds. Check generated shortcuts, variables and other includes yourself.
- With `mpris` or `custom/playerctl` directly in a module list, ISAI adds
  a **♫** toggle. Your existing player controls stay in place. Other layouts get
  [the full track module](../README.md#hyprland-and-waybar). Nested groups
  and external includes may conceal a media module. Use the shortcut alone if unsure.

## Placement and fullscreen

With the current Lua rule loaded, move and resize the floating window on one
monitor. Save its relative coordinates and optionally pin it across workspaces.

```sh
isai placement --pin --opacity 85
```

Reload Hyprland when convenient and reopen the widget. The data file is
`$XDG_CONFIG_HOME/isai-widget/placement` (default `~/.config/isai-widget/placement`).
Use `isai placement --reset` and repeat the reload to return to defaults.
Legacy Hyprlang rules do not load this file. Reset it after disconnecting
a saved monitor if window placement is unexpected.

The Lua rule asks Hyprland to leave initial focus with your current app.
Click the widget to use its keyboard controls. Dedicated windows check
the target output on launch and the mapped window about every two seconds.
ISAI blocks launch if it detects fullscreen content or cannot query a
Hyprland session. A detected fullscreen window on the same active workspace
closes the widget. This is polling, so a brief overlap is possible.
Reopen it manually. Use `--allow-fullscreen` for an explicit override.
A hidden widget skips repainting. Its playback and audio services can continue.
Use `isai --open --idle-close 120` to close after two minutes of inactivity.

## Other optional launchers

- Run `isai menu` with Rofi, or point a custom panel launcher at that command.
  Close an existing widget before switching modes. No QuickShell files are changed.
- In sessions that process XDG autostart files, copy
  [isai-autostart.desktop](../integrations/isai-autostart.desktop) to your
  user autostart directory. The session needs `isai` and Kitty on PATH.
  This opens a local-only widget once, with a two-minute idle timeout.
  Remove your copy to disable it. The installer never enables autostart.
- Use `isai --open` when an existing widget should stay open.
  Use `isai --toggle` for a two-way button.

## Check an update or undo the installation

Run `isai doctor` after a dots update. It reports tools, palette, paths
and changes to managed files. Review paths before sharing its output.
If a file changed, compare it with the retained backup and preserve your
customizations. Never blindly restore an old bar layout over a new one.

Close the widget. Preview with `isai uninstall --check`, then use
`isai uninstall --apply` to restore unchanged files **and remove the app**.
Preferences, local lyrics, placement and backup records remain.
For a v0.20 installation use `./uninstall.sh --check`, then
`./uninstall.sh --no-reload` from the source folder before installing the
new version with the same options, including `--waybar` if desired.
See the [migration guide](guide.md#upgrading-from-music-aesthetic) for older names.

## Validation and remaining checks

Tested in temporary profiles using the [KoolDots development snapshot](https://github.com/LinuxBeginnings/Hyprland-Dots/tree/ff9894c747911338c847795c9c37a4c9d1bd0b75),
its keybind helpers and TOP-Default layout, a minimal loader and Hyprland
0.57.2 configuration validation. Tests covered shortcut-only, optional
Waybar, a saved placement, upgrades and restoration. The older JaKooLit
configuration received a preflight check only.

Before recommending this for a full desktop, test focus, fullscreen transitions,
a second scaled display, actual keypresses, layout switching, a dots upgrade
and uninstall on a disposable session. Record the distro, compositor version,
dots revision and bar name. See [performance measurements](performance.md).
