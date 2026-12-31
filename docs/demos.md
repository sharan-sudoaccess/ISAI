# ISAI in motion

[Home](../README.md) · [Static screenshots](screenshots/) · [Keyboard guide](guide.md#controls)

These silent recordings use synthetic captions and a simulated spectrum.
Expand a section to see a loop. Commands assume an installed copy of ISAI.

<details>
<summary>Toggle floating lyrics on Hyprland and change Wallust colors</summary>

[Setup and still images](hyprland.md). The custom Waybar button toggles
the silent preview. The second clip shows the same paused window as its
Kitty palette changes.

![Waybar opens and closes a floating ISAI window](../assets/demos/widget-toggle.gif)

![ISAI switches from dark to light and back as Wallust updates](../assets/demos/wallust-theme.gif)
</details>

<details>
<summary>Follow multilingual captions</summary>

From the source checkout, run `isai --widget --demo --lrc examples/world.lrc`.
Press **n** to advance a line.

![Captions change with the clock in a wide Kitty window](../assets/demos/lyrics.gif)
</details>

<details>
<summary>Open and close the Kitty widget</summary>

Run `isai --toggle --demo` twice, once to open the preview and once to close it.

![A separate lyric window opens over the terminal and closes](../assets/demos/widget.gif)
</details>

<details>
<summary>Compare four layouts</summary>

Run `isai --widget --demo` and press **f** to move between views.

![Auto, fullscreen, minimal and compact layouts](../assets/demos/layouts.gif)
</details>

<details>
<summary>Browse themes with German captions</summary>

Run `isai --widget --languages-demo --language german`, press **g** and
use the arrows.

![Selection moves across a gallery of named palettes](../assets/demos/themes.gif)
</details>

<details>
<summary>Compare spectrum styles</summary>

Run `isai --widget --demo --theme nord` and press **b** to change the bars.

![Bars, mirror, dots and wave in a silent demo](../assets/demos/spectrum.gif)
</details>

<details>
<summary>Step through languages</summary>

Run `isai --widget --languages-demo --language spanish`. Press **Space**
to pause, then **n** to step forward or **p** to step back.

![Spanish, French, German, Portuguese, Italian, Russian and Arabic captions](../assets/demos/languages.gif)
</details>

<details>
<summary>Navigate settings</summary>

Press **s**, then **1**, **2**, **3** or **4**. Use **Esc** to leave without saving.

![The four settings tabs in the live interface](../assets/demos/settings.gif)
</details>
