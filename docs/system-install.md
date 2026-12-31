# Install ISAI once for all users

Choose one method. Each account runs ISAI as a normal user and keeps its own
settings, Wallust palette, cached lyrics and playback session. A shared install
adds no keybindings, startup entries or Waybar modules. Use the optional
[KoolDots steps](kooldots.md) for your own desktop.

## Native packages

Download the matching x86-64 package from the
[v0.27.0 preview](https://github.com/sharan-sudoaccess/ISAI/releases/tag/v0.27.0)
and run the relevant command in the download folder. These are direct downloads
built for this project. They are outside the distributions' repositories.

| System | Install | Remove |
| --- | --- | --- |
| Ubuntu 24.04 | `sudo apt install ./isai_0.27.0-1ubuntu24.04_amd64.deb` | `sudo apt remove isai` |
| Ubuntu 26.04 | `sudo apt install ./isai_0.27.0-1ubuntu26.04_amd64.deb` | `sudo apt remove isai` |
| Fedora 44 | `sudo dnf install ./isai-0.27.0-1.fc44.x86_64.rpm` | `sudo dnf remove isai` |
| Arch Linux | `sudo pacman -U ./isai-0.27.0-1-x86_64.pkg.tar.zst` | `sudo pacman -R isai` |

Packages provide `/usr/bin/isai` and a private environment under `/usr/lib/isai`.
They include Python libraries built for the distribution's Python minor version.
Install a matching build after a Python minor upgrade. To build locally, use
`bash packaging/native.sh` on the target distribution with the tools listed
in [the build workflow](../.github/workflows/native.yml). Packages appear under
`dist/native`. Building requires network access for the Python dependencies.

## Shared installation from source

From the extracted source folder, run `./install.sh --packages` and install the
listed dependencies. Use the distribution's Python 3.12 or newer. Start the
installer as your normal user. It requests sudo for the final file operations.

```sh
./install.sh --system --check
./install.sh --system
```

This places the launcher at `/usr/local/bin/isai` and the private environment
at `/usr/local/lib/isai`. It refuses to overwrite an existing installation.
Close the widgets before removal or replacement. To upgrade a source install,
remove it with the following commands and run the new installer.

```sh
./uninstall.sh --system --check
./uninstall.sh --system
```

## Start playback

In each user's graphical session, run `command -v isai` to see which install
takes priority. A previous personal copy may appear first on PATH. Use the
absolute system path to select the shared copy, or adjust the session PATH.
Run `isai --demo` for a silent preview or `isai --toggle --no-visualizer`
for live lyrics in Kitty. Never run the player with sudo.

Each user can enable the optional launcher in KoolDots. For manual Hyprland
setup use `isai --export-desktop ~/isai-snippets`. The managed `isai integrate`
and `isai uninstall` commands are for personal standalone installations.
