-- Load once from your Hyprland Lua config. Change the binding if needed.
hl.window_rule({
    match = { class = "^music-aesthetic$" },
    float = true,
    size = "monitor_w*0.36 monitor_h*0.56",
    move = "monitor_w-window_w-16 44",
    animation = "popin 86%",
})
hl.bind("SUPER + ALT + M", hl.dsp.exec_cmd("music-aesthetic --toggle"),
    { description = "Toggle synchronized lyrics" })
-- Keep only the lyrics widget visible across workspaces.
hl.bind("SUPER + ALT + P", hl.dsp.window.pin({ window = "class:^(music-aesthetic)$" }),
    { description = "Pin or unpin lyrics across workspaces" })
