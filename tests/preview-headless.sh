#!/bin/bash
# Capture silent previews only inside a fresh Xvfb server. No live desktop inputs.
set -euo pipefail
output=$(realpath -m "${1:?Choose a new output directory}")
mkdir "$output"
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
export HOME="$scratch" XDG_CONFIG_HOME="$scratch/.config" XDG_CACHE_HOME="$scratch/.cache"
unset XDG_DATA_HOME MUSIC_AESTHETIC_PALETTE
unset DISPLAY WAYLAND_DISPLAY KITTY_WINDOW_ID KITTY_LISTEN_ON DBUS_SESSION_BUS_ADDRESS
export LIBGL_ALWAYS_SOFTWARE=1
app=$(command -v music-aesthetic)
count=$(grep -Ec '^\[[0-9]+:' "$(dirname "$0")/../services/languages.lrc")
xvfb-run -a -n 211 -s '-screen 0 1470x880x24 -nolisten tcp' bash -s -- "$output" "$app" "$count" <<'VIRTUAL'
set -euo pipefail
[[ "${DISPLAY:?}" =~ ^:[0-9]+$ ]]
output=$1
app=$2
count=$3
capture() {
    sleep .35
    maim -u -i "$id" "$output/$1.png"
}
preview() {
    local kind=$1
    shift
    # Settings saved by one scenario must not affect another scenario.
    local HOME="$HOME/$kind"
    local XDG_CONFIG_HOME="$HOME/.config" XDG_CACHE_HOME="$HOME/.cache"
    export HOME XDG_CONFIG_HOME XDG_CACHE_HOME
    mkdir -p "$HOME"
    # The widget socket uses the Wayland session name. Give this Xvfb run its own.
    kitty -c NONE -o linux_display_server=x11 -o font_size=13 -o remember_window_size=no \
        -o initial_window_width=62c -o initial_window_height=28c -o window_padding_width=10 \
        --title "Preview-$kind" env WAYLAND_DISPLAY="ma-preview-$$" "$app" "$@" &
    client=$!
    sleep 3
    id=$(xdotool search --name "^Preview-$kind$" | head -1)
    [[ -n "$id" ]]
    xdotool mousemove 1400 830 windowfocus "$id"
    if [[ "$kind" == setup ]]; then
        capture setup
        xdotool key Right slash t a Return
        capture setup-ta
        xdotool key Down Left Down Left Return
        wait "$client"
        grep -q "ui_language: ta" "$HOME/.config/music-aesthetic/preferences.yaml"
        grep -q "offline: true" "$HOME/.config/music-aesthetic/preferences.yaml"
        return
    fi
    xdotool key space
    if [[ "$kind" == locale ]]; then
        capture tamil-ui
        xdotool key i
        capture tamil-menu
        xdotool key slash
        capture tamil-picker
        xdotool key Escape
        sleep .3
        xdotool key 4
        capture tamil-privacy
        xdotool windowsize "$id" 282 252 key i
        capture tamil-tiny
        xdotool windowsize "$id" 691 605 key Escape
        sleep .4
        for section in question g e m; do
            xdotool key "$section"
            capture "tamil-$section"
            if [[ "$section" == e || "$section" == g ]]; then
                xdotool windowsize "$id" 248 299
                capture "tamil-$section-small"
                xdotool windowsize "$id" 691 605
            fi
            xdotool key Escape
            sleep .3
        done
    elif [[ "$kind" == gallery ]]; then
        xdotool key g asterisk Right Right asterisk b
        capture gallery
        xdotool key f
        capture gallery-favorites
        xdotool key f
        xdotool windowsize "$id" 1220 800
        capture gallery-wide
        xdotool windowsize "$id" 278 246 key End
        capture gallery-narrow
        xdotool windowsize "$id" 691 605 key Home Return
        sleep 1.6
        capture aurora
        xdotool key space
        sleep 1.3
        capture aurora-playing
        xdotool key space
        xdotool key shift+b
        sleep 1.6
        capture tides
        xdotool key shift+b
        sleep 1.6
        capture solid
    elif [[ "$kind" == palette ]]; then
        xdotool key e Right Right Right Right Right
        capture palette
        xdotool key e f f a a 6 6
        capture palette-hex
        xdotool key Return n m o o n Return
        xdotool windowsize "$id" 285 248 key End
        capture palette-small
        xdotool windowsize "$id" 691 605 key Return
        sleep 1
        capture palette-saved
        test -f "$HOME/.config/music-aesthetic/themes/moon.yaml"
    elif [[ "$kind" == access ]]; then
        xdotool key s
        capture general
        xdotool key 4
        capture privacy
        xdotool key End plus
        capture providers
        xdotool windowsize "$id" 278 245
        capture privacy-tiny
        xdotool windowsize "$id" 691 605
        xdotool key 3 j j j Right
        capture contrast-menu
        xdotool windowsize "$id" 278 245
        capture settings-tiny
        xdotool key shift+Tab
        capture lyrics-tiny
        xdotool key Return
        sleep 1.6
        xdotool key n n n n
        capture contrast-tiny
        xdotool windowsize "$id" 691 605
        capture contrast
        xdotool key question
        capture shortcuts
        xdotool key End
        capture shortcuts-end
        xdotool key Escape
        sleep .3
    elif [[ "$kind" == visuals ]]; then
        sleep .8
        xdotool windowsize "$id" 1310 790 key n n n
        capture fullscreen
        xdotool key b
        sleep 1.4
        capture mirror
        xdotool key f
        sleep 1.4
        capture minimal
        xdotool key f b
        xdotool windowsize "$id" 590 512
        sleep 1.4
        capture compact
        xdotool key b
        sleep 1.4
        capture wave
        xdotool key s Tab Tab j
        capture visuals-menu
        xdotool key Escape
        sleep .3
    elif [[ "$kind" == picker ]]; then
        xdotool key s
        sleep 1
        capture settings
        xdotool key slash
        capture languages-list
        xdotool key End
        capture languages-end
        xdotool key t a
        capture languages-tamil
        xdotool key asterisk
        capture favorite
        xdotool key Return
        capture languages-draft
        xdotool key Escape
        sleep .3
        xdotool key slash f a
        capture languages-persian
        xdotool key Return
        sleep .3
        xdotool windowsize "$id" 354 335 key slash
        capture languages-small
        xdotool key z z
        capture languages-empty
        xdotool key Escape
        sleep .3
    elif [[ "$kind" == gap ]]; then
        capture gap
    elif [[ "$kind" == tamil ]]; then
        sleep 1
        xdotool key m
        sleep .55
        capture matches
        xdotool key Escape
        sleep .3
        xdotool key n n n n
        capture tamil
        xdotool windowsize "$id" 450 550
        capture tamil-wrapped
    elif [[ "$kind" == rtl ]]; then
        capture rtl
        xdotool key s
        sleep .3
        xdotool key 3 k h
        capture rtl-menu
        xdotool key Escape
        sleep .3
    else
        for ((i=0; i<count; i++)); do
            capture "$kind-$i"
            if ((i+1<count)); then xdotool key n; fi
        done
        xdotool key s
        sleep .3
        xdotool key j j j j j j l l l
        capture "$kind-menu"
        xdotool key Escape
        sleep .3
        xdotool windowsize "$id" 1250 700 key p p p p p
        capture "$kind-wide"
        xdotool windowsize "$id" 414 476 key p
        capture "$kind-narrow"
    fi
    xdotool key q
    wait "$client"
}
if [[ "${PREVIEW_UI_ONLY:-}" == 1 ]]; then
    preview setup --setup --ui-language en
    preview locale --tamil-demo --widget --language tamil --ui-language ta
    exit 0
fi
if [[ ${PREVIEW_GALLERY_ONLY:-} == 1 ]]; then
    preview gallery --tamil-demo --widget --language tamil
    exit 0
fi
if [[ ${PREVIEW_PALETTE_ONLY:-} == 1 ]]; then
    preview palette --tamil-demo --widget --language tamil
    exit 0
fi
if [[ ${PREVIEW_ACCESS_ONLY:-} == 1 ]]; then
    preview access --tamil-demo --widget
    exit 0
fi
if [[ ${PREVIEW_MATCHES_ONLY:-} == 1 ]]; then
    preview tamil --tamil-demo --widget
    exit 0
fi
if [[ ${PREVIEW_VISUALS_ONLY:-} == 1 ]]; then
    preview visuals --tamil-demo --widget --view fullscreen
    exit 0
fi
preview gallery --tamil-demo --widget --language tamil
preview palette --tamil-demo --widget --language tamil
preview access --tamil-demo --widget
preview picker --languages-demo --widget
if [[ ${PREVIEW_SETTINGS_ONLY:-} == 1 ]]; then exit 0; fi
printf '[00:08]Welcome back\n[00:12]A new day begins\n' > "$HOME/gap.lrc"
preview visuals --tamil-demo --widget --view fullscreen
preview gap --demo --lrc "$HOME/gap.lrc" --widget
preview widget --languages-demo --widget
preview standard --languages-demo
preview tamil --tamil-demo --widget
preview rtl --languages-demo --language arabic --widget
VIRTUAL
