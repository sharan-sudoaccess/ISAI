# Widget performance

Three paired runs on one Linux machine, with a silent demo in an 80×28
Kitty window on a private Xvfb server. CPU is the ISAI process's share of
one logical CPU. Memory is its resident set. These measurements exclude
Kitty, the X server, compositor, player, spectrum and network requests.

| Version | Playing CPU, median (range) | Paused CPU, median (range) | Paused RSS, median |
| --- | --- | --- | --- |
| 0.20.0 | 29.00% (23.00–29.33) | 21.00% (19.67–21.17) | 74.7 MiB |
| 0.25.0 preview | 22.33% (12.67–25.99) | 0.67% (0.67–0.83) | 74.6 MiB |

The strongest result was the drop in paused CPU. An unchanged paused
screen now waits between repaints and the animation thread sleeps when
empty. Active CPU varied substantially. A real player, CAVA, Hyprland polling,
other fonts or different window sizes can change the results.

## Reproduce the comparison

Use two isolated installations, a fresh home and a separate Xvfb display.
For each version, run Kitty with an empty configuration, X11 software
rendering, 80 columns and 28 rows, launching `isai --widget --demo --no-visualizer`.
Wait three seconds, sample for six seconds, press Space to pause,
wait one second and sample for another six seconds. Repeat three times.

For the ISAI child PID, subtract the initial user and system ticks in
`/proc/PID/stat` from their final values. Divide by `getconf CLK_TCK` and
elapsed seconds, then multiply by 100. Read VmRSS from `/proc/PID/status`
after each sample. The figures above use the median of each set of three.

For a separate in-memory renderer check, run `python benchmark.py --frames 250`
in the development environment. One 120×32 run produced 274 compositions
and 240 diffed repaints per second. This measures throughput without a
terminal. It does not predict the frame rate of live playback.
