# Configure ISAI

[Home](../README.md) · [Settings demo](../assets/demos/settings.gif) · [Complete example](../config/config.yaml)

## Set preferences without editing files

Run `isai --setup` for the initial choices. During playback press **s**.
Use ↑ and ↓ to move and ← and → to change values. **Enter** saves the
draft. **Esc** cancels it.

| Key | Section | Examples |
| --- | --- | --- |
| 1 | General | Theme, caption size, timing |
| 2 | Lyrics | Language, typeface, direction, local version |
| 3 | Visuals | Layout, spectrum style, background, interface |
| 4 | Privacy | Online access, artwork, providers |

Press **/** during playback, type a language name or code such as
`es`, and press **Enter**. Star a result with `*` to pin it. Use **i** to
change the menu language independently.

## Try a separate profile

Copy [config.yaml](../config/config.yaml) to a new file called
`evening.yaml`. Edit the matching fields in that copy. This excerpt
selects Spotify, prefers Spanish and keeps the spectrum off.

```yaml
app:
  player: spotify
  visualizer: false
language:
  preference: spanish
  favorites: [spanish, english, german, hindi]
visuals:
  view: compact
  motion: "off"
  background: solid
theme:
  name: nord
```

Check the file, then launch from the same directory.

```sh
isai --config evening.yaml --check
isai --config evening.yaml --widget
```

Changes made in the menu with a custom config apply to that session.
Edit the YAML to keep them. Quote `"off"` to preserve the text value.

## Find your saved settings

On a fresh install, ISAI reads `~/.config/isai/config.yaml`. Menu choices
in `preferences.yaml` override those settings. To reset menu choices,
close ISAI and move `preferences.yaml` to a backup location. Restore
that file to undo the reset. Per-song offsets are separate. Use **0**
during playback to clear the current song's offset.

For custom XDG directories see [paths](dependencies.md#paths). Older
profiles may still use [Music Aesthetic directories](guide.md#upgrading-from-music-aesthetic).
See [privacy and storage](guide.md#privacy-and-storage) before sharing logs.
