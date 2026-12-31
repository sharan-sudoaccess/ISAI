# Linux compatibility

[Home](../README.md) · [Packages](system-install.md) · [Dependencies](dependencies.md) · [Hyprland](hyprland.md)

ISAI runs in a Linux terminal. Kitty supports artwork and shaped lyrics.
Hyprland and Waybar are optional. The native v0.27.1 preview packages target
x86-64 and the distribution's Python minor version.

| System | v0.27.1 package | Standalone installer CI |
| --- | --- | --- |
| Arch Linux | `.pkg.tar.zst` | Arch base |
| Fedora 44 | `.rpm` | Fedora 44 |
| Ubuntu 24.04 LTS | `.deb` for 24.04 | Ubuntu 24.04 |
| Ubuntu 26.04 LTS | `.deb` for 26.04 | Ubuntu 26.04 |
| Debian 13 | Use the standalone installer | Debian 13 |
| openSUSE Tumbleweed | Use the standalone installer | Tumbleweed |

[Native builds](https://github.com/sharan-sudoaccess/ISAI/actions/runs/52956001774)
checked that Pango loaded under an unprivileged account.
[Installer checks](https://github.com/sharan-sudoaccess/ISAI/actions/runs/52956001733)
covered standalone installation, checks, desktop snippet export and removal.
After a Python minor upgrade, use a matching build.

## Desktop testing

The v0.27.1 fixes were exercised during development on Hyprland 0.57.2
with the optional KoolDots Lua rules enabled. An Arch VM and an Ubuntu
26.04.1 container using the VM's display ran the shortcut and Waybar tests.
The widget opened as a floating window and closed on the next toggle.
The [desktop recordings](hyprland.md) use the released Arch build,
a custom Waybar layout and offline demo content.

The container tests do not cover a full Ubuntu login or live Spotify playback.
The Fedora and Ubuntu 24.04 package checks do not establish desktop behavior
on those distributions.

## Check your installation

Run `isai --version`, `isai --check` and `isai --demo` as your desktop user.
For missing scripts, install the matching [fonts](dependencies.md).
CAVA is optional for the live spectrum. For a desktop issue, include the
distribution, ISAI version, Hyprland version, installation method and whether
the silent demo reproduces it. Remove personal paths and track information
before sharing logs.
