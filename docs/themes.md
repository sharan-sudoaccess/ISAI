# Themes and visualizers

[Home](../README.md) · [Watch the gallery](../assets/demos/themes.gif) · [Watch the spectrum](../assets/demos/spectrum.gif)

## Find a palette

Run `isai --widget --languages-demo --language german` and press **g**.
Use the arrows to compare colors, `*` to pin a favorite, **f** to see
favorites and **Enter** to apply. From Settings, press **Enter** again
to save the draft. **Esc** cancels.

![Eight themes side by side with German text](screenshots/gallery-wide.png)

Run `isai --list-themes` for available names. Try a theme for one session.

```sh
isai --widget --demo --theme catppuccin --background aurora
```

Album artwork can influence the colors. For a fixed palette, set
`artwork.adaptive` to `false` in your [configuration](configuration.md).
For wallpaper colors, see [Wallust](../integrations/README.md#wallust).

## Create and share a theme

Press **e** to edit a copy. Pick a color with ↑ and ↓, try alternatives
with ← and → and press **n** to name the copy. See the
[palette editor](guide.md#palette-editor) for exact hex colors.

From the source folder, try the included Lagoon example. Use a new
filename when exporting.

```sh
isai --import-theme examples/lagoon.yaml
isai --widget --demo --theme lagoon
isai --theme lagoon --export-theme lagoon-copy.yaml
```

## Adjust movement

During playback **b** cycles bars, mirror, dots and wave. **Shift+B**
cycles cover colors, Aurora, Tides and Solid. **v** starts or stops
the spectrum. Save a style under **Settings → Visuals**.

The silent demo simulates the spectrum. Live mode needs
[CAVA](guide.md#live-spectrum) and reflects the whole default audio output.
For still artwork and fewer distractions, try

```sh
isai --widget --view minimal --motion off --no-visualizer --contrast high
```
