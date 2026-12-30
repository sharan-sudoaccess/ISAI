-- ISAI only reads a data file containing monitor-relative coordinates.
local rule = {
    match = { class = "^isai$" },
    float = true,
    no_initial_focus = true,
    size = "monitor_w*0.36 monitor_h*0.56",
    move = "monitor_w-window_w-16 44",
    animation = "popin 86%",
}
local config = os.getenv("XDG_CONFIG_HOME")
if not config or config:sub(1, 1) ~= "/" then config = os.getenv("HOME") .. "/.config" end
local file = io.open(config .. "/isai-widget/placement", "r")
if file then
    local line = file:read("*l") or ""
    file:close()
    local name, x, y, w, h, pin, opacity = line:match(
        "^([%w_.%-]+) (%d%.%d+) (%d%.%d+) (%d%.%d+) (%d%.%d+) ([01]) (%d+)$")
    if name and tonumber(x)+tonumber(w) <= 1.001 and tonumber(y)+tonumber(h) <= 1.001
        and tonumber(w) >= 0.05 and tonumber(h) >= 0.05
        and tonumber(opacity) >= 40 and tonumber(opacity) <= 100 then
        rule.monitor = name .. " silent"
        rule.move = "monitor_w*" .. x .. " monitor_h*" .. y
        rule.size = "monitor_w*" .. w .. " monitor_h*" .. h
        rule.pin = pin == "1"
        rule.opacity = tostring(tonumber(opacity) / 100)
    end
end
hl.window_rule(rule)
hl.bind("SUPER + ALT + M", hl.dsp.exec_cmd("isai --toggle"),
    { description = "Toggle synchronized lyrics" })
-- Keep only the lyrics widget visible across workspaces.
hl.bind("SUPER + ALT + P", hl.dsp.window.pin({ window = "class:^(isai)$" }),
    { description = "Pin or unpin lyrics across workspaces" })
