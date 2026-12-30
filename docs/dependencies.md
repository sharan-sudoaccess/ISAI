# ISAI — Dependencies

## Runtime (pip)

| Package | Version | Used by | Purpose |
|---|---|---|---|
| `dbus-fast` | >=5.2,<6 | services/mpris.py | Session bus transport and signals |
| `wcwidth` | >=0.9.6 | renderer, utils | Grapheme boundaries and terminal widths |
| `requests` | >=2.31 | providers/* | HTTP for all lyric providers (sync, pooled) |
| `Pillow` | >=10.0 | wrappers/image.py | album art decode, resize, blur, gradient overlays |
| `PyYAML` | >=6.0 | config/, theme/ | YAML settings + theme files |
| `cairocffi` | >=1.7,<2 | renderer/typography.py | Cairo rendering |
| `pangocffi` | >=0.14,<0.15 | renderer/typography.py | Pango layout |
| `pangocairocffi` | >=0.7,<0.8 | renderer/typography.py | Pango and Cairo integration |

## Linux tools and libraries

| Component | When it is needed |
|---|---|
| Python 3.12+ and uv or venv with pip | Install from the source folder or a local wheel |
| Session D-Bus and an MPRIS player | Live playback through the native backend |
| playerctl | Waybar, forced playerctl mode and fallback playback |
| Kitty | Widget launcher, graphics and shaped captions. Other terminals can show native text |
| Pango 1.50+, Cairo, HarfBuzz and Noto fonts | Shaped multilingual captions in Kitty |
| Fontconfig and Pillow with RAQM | Tamil fallback when Pango is unavailable |
| CAVA with PulseAudio support | Optional spectrum of the default output |
| Hyprland with a matching config validator | Optional desktop shortcut and Lua window rules |
| Waybar | Optional clickable track module |

Use the command for your distribution. These install the terminal and
rendering tools. The app installer creates a private Python environment.
Keep your existing compositor packages and dotfiles. Install Waybar only if
you want the bar integration. CAVA is optional and needs a working audio
backend. The app can run without it using `--no-visualizer`.

### Debian and openSUSE

Use `./install.sh --packages debian` for Debian 13 or
`./install.sh --packages opensuse` for Tumbleweed. Review the printed
command before running it. Linux Mint and Zorin use Ubuntu package hints.
Check Python 3.12 or newer on derivatives. Rofi is optional for `isai menu`.

### Nix development shell

The [experimental shell](../shell.nix) uses the local nixpkgs channel.
From a source checkout try `nix-shell --run 'uv run --no-project --python python3 --with-requirements requirements.txt python main.py --languages-demo --check'`.
Install Noto fonts in the host configuration. This environment has not
been tested on NixOS. It leaves desktop configuration to the user.

### Arch Linux

On an up-to-date system, install the following packages. See the Arch
package entries for [playerctl](https://archlinux.org/packages/extra/x86_64/playerctl/),
[Noto](https://archlinux.org/packages/extra/any/noto-fonts/) and
[CJK fonts](https://archlinux.org/packages/extra/any/noto-fonts-cjk/).

```sh
sudo pacman -S --needed python python-pip kitty playerctl fontconfig cairo pango harfbuzz noto-fonts noto-fonts-cjk
```

### Fedora

The [Noto metapackage](https://packages.fedoraproject.org/pkgs/google-noto-fonts/google-noto-fonts-all/)
and [CJK family](https://packages.fedoraproject.org/pkgs/google-noto-sans-cjk-fonts/google-noto-sans-cjk-fonts/)
provide broad coverage. For a smaller installation select individual
fonts such as [Tamil](https://packages.fedoraproject.org/pkgs/google-noto-fonts/google-noto-sans-tamil-fonts/).
Check [playerctl](https://packages.fedoraproject.org/pkgs/playerctl/playerctl/)
and [Kitty](https://packages.fedoraproject.org/pkgs/kitty/kitty/) in your release.

```sh
sudo dnf install python3 python3-pip kitty playerctl fontconfig cairo pango harfbuzz google-noto-fonts-all google-noto-sans-cjk-fonts
```

### Ubuntu

Target Python 3.12+ on Ubuntu 24.04 or 26.04. Check the Ubuntu package
index for [playerctl](https://packages.ubuntu.com/noble/playerctl) and
[Noto](https://packages.ubuntu.com/noble/fonts-noto-core). If a package
is unavailable check your release and enabled repositories.

```sh
sudo apt update
sudo apt install python3 python3-venv kitty playerctl fontconfig libpangocairo-1.0-0 libfribidi0 fonts-noto-core fonts-noto-cjk
```

### Check the installation

The installer reads `ID` and `ID_LIKE` from `/etc/os-release`.
`./install.sh --packages arch`, `--packages fedora` or `--packages ubuntu`
prints a command without executing it. Derivative distributions can have
different repositories. Review package names before installing.

Run `./install.sh --standalone --check` before installing. Afterward,
`isai --check` reports local features and font coverage.
A warning identifies an unavailable feature. Checks for a required tool,
invalid configuration or missing bundled previews return a failure.

## Dev / test

| Package | Purpose |
|---|---|
| `pytest` | unit tests |
| `pytest-cov` | coverage report |
| `ruff` | lint |
| `mypy` | static typing checks |
| `types-requests`, `types-PyYAML` | stubs for mypy |

## Python stdlib used (no external deps)

- `subprocess` — playerctl invocation
- `threading` — five worker threads
- `json` — cache serialization
- `bisect` — sync engine (`bisect_right`)
- `pathlib`, `os` — config/cache paths
- `dataclasses` — all models
- `logging` — structured logging base
- `datetime` — cache TTL, event timestamps
- `abc` — abstract ports
- `enum` — event types, easing
- `re` — LRC parsing, normalization
- `time` — pacing

## Paths

Absolute values of `XDG_CONFIG_HOME`, `XDG_CACHE_HOME` and `XDG_DATA_HOME`
override the default configuration, cache and local lyrics roots respectively.
Empty or relative values use the defaults. On an upgrade with custom XDG
paths, move existing files from the defaults if needed. The installer keeps
its own environment, backup record and launcher under the chosen prefix.


| Path | Default |
|---|---|
| config | `~/.config/isai/config.yaml` (fallback repo `config/`) |
| local lyrics | `~/.local/share/isai/lyrics/` |
| cache dir | `~/.cache/isai/` |
| logs | `~/.cache/isai/logs/` |
