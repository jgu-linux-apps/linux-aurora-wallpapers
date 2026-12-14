#!/usr/bin/env bash
# Runs inside the private D-Bus session started by run.sh. Do not run directly.
set -uo pipefail
OUT=$1; ROOT=$2
APP="$ROOT/app/bin/linux-aurora-wallpapers"
NAME=com.jgu.LinuxAuroraWallpapers
export GSETTINGS_SCHEMA_DIR="$ROOT/build/schemas"
# APP_LANG=en|pl tests the app's own language setting; otherwise the language is forced for stable shots
if [ -n "${APP_LANG:-}" ]; then unset AURORA_WALLPAPERS_LANG; else export AURORA_WALLPAPERS_LANG=${AURORA_WALLPAPERS_LANG:-pl}; fi
export AURORA_WALLPAPERS_NO_SYSTEMD=1
export NO_AT_BRIDGE=1 GTK_A11Y=none    # the nested session has no AT-SPI registry

gsettings set org.gnome.shell disable-user-extensions false
# a running wallpaper extension (a stub from run.sh) so the conflict banner shows
gsettings set org.gnome.shell enabled-extensions "['aw-test-helper@jgu', 'randomwallpaper@iflow.space']"
gsettings set org.gnome.desktop.interface color-scheme "${COLOR_SCHEME:-prefer-dark}"
gsettings set $NAME window-maximized true
gsettings set $NAME style "${APP_STYLE:-black}"
gsettings set $NAME language "${APP_LANG:-system}"
[ -n "${LIB_LIMIT:-}" ] && gsettings set $NAME library-limit-mb "$LIB_LIMIT"
gsettings set $NAME provider-bing-enabled true      # the optional source, so its page is shown too     # the app's own style: black, aurora, system

gnome-shell --headless --virtual-monitor 1366x768 > "$OUT/shell.log" 2>&1 &
cleanup() { kill $(jobs -p) 2>/dev/null; wait 2>/dev/null; }
trap cleanup EXIT
for _ in $(seq 60); do
    gdbus introspect --session -d org.jgu.AwTest -o /org/jgu/AwTest >/dev/null 2>&1 && break
    sleep 0.5
done
ev() { gdbus call --session -d org.jgu.AwTest -o /org/jgu/AwTest -m org.jgu.AwTest.Eval "$1" | sed -e "s/^('//" -e "s/',)$//"; }
shot() { gdbus call --session -d org.jgu.AwTest -o /org/jgu/AwTest -m org.jgu.AwTest.Screenshot "$OUT/shots/$1.png" >/dev/null; echo "shot $1"; }
PTR='global._awPointer ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.POINTER_DEVICE); const d = global._awPointer; const t = GLib.get_monotonic_time();'
click() {
    ev "$PTR d.notify_absolute_motion(t, $1, $2); return true" >/dev/null; sleep 0.3
    ev "$PTR d.notify_button(t, Clutter.BUTTON_PRIMARY, Clutter.ButtonState.PRESSED); return true" >/dev/null; sleep 0.1
    ev "$PTR d.notify_button(t, Clutter.BUTTON_PRIMARY, Clutter.ButtonState.RELEASED); return true" >/dev/null
}
ev "Main.overview.hide(); return true" >/dev/null

export WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1)
side() { click 110 "$1"; sleep "${2:-6}"; }
t0=$(date +%s%N)
GDK_BACKEND=wayland "$APP" > "$OUT/app.log" 2>&1 &
APP_PID=$!
for _ in $(seq 100); do
    ev "return global.get_window_actors().some(a => a.meta_window.title === 'Aurora Wallpapers')" | grep -q true && break
    sleep 0.1
done
echo "measure: window shown after $(( ($(date +%s%N) - t0) / 1000000 )) ms"
rss() { echo "measure: memory $1: $(( $(ps -o rss= -p $APP_PID) / 1024 )) MB"; }
sleep 15                        # Discover loads from Wikimedia and NASA
rss "Discover loaded"
shot 01-discover
click 900 740; sleep 0.5        # focus the window (the first click only focuses it)
# change-now over D-Bus, the way the extension will send it: picks and downloads a new photo
gdbus call --session --dest $NAME --object-path /com/jgu/LinuxAuroraWallpapers \
    --method org.freedesktop.Application.ActivateAction change-now '[]' '{}' >/dev/null
for _ in $(seq 60); do grep -q '"busy": false' "$XDG_DATA_HOME/linux-aurora-wallpapers/state.json" 2>/dev/null && break; sleep 1; done
sleep 2
shot 02-after-change-now
click ${ALL_X:-1260} ${ALL_Y:-650}; sleep 4
shot 03-featured-all
click 820 ${HERO_Y:-400}; sleep 6          # first card of "See all"
shot 04-preview
side ${DAILY_Y:-219} 25; shot 05-daily
side ${WM_Y:-426} 10;    shot 06-wikimedia
side ${NASA_Y:-464} 10;  shot 07-nasa
side ${BING_Y:-502} 10;  shot 07b-bing
side ${HIST_Y:-333} 3;   shot 08-history
gapplication action $NAME preferences; sleep 2; shot 08b-preferences
ev "$PTR d.notify_absolute_motion(t, 680, 500); return true" >/dev/null; sleep 0.3
for _ in $(seq ${PREF_SCROLL:-12}); do ev "$PTR d.notify_discrete_scroll(t, Clutter.ScrollDirection.DOWN, Clutter.ScrollSource.WHEEL); return true" >/dev/null; sleep 0.1; done
sleep 2; shot 08c-preferences-disk
if [ -n "${LIVE_LANG:-}" ]; then
    # switch the language with Preferences open: the window is rebuilt and Preferences reopen
    gsettings set $NAME language "$LIVE_LANG"; sleep 3; shot 08d-language-$LIVE_LANG
    echo "windows after the switch: $(ev "return global.get_window_actors().map(a => a.meta_window.title)")"
fi
KB='global._awKeyboard ??= global.stage.context.get_backend().get_default_seat().create_virtual_device(Clutter.InputDeviceType.KEYBOARD_DEVICE); const k = global._awKeyboard; const t = GLib.get_monotonic_time();'
ev "$KB k.notify_keyval(t, Clutter.KEY_Escape, Clutter.KeyState.PRESSED); return true" >/dev/null
ev "$KB k.notify_keyval(t, Clutter.KEY_Escape, Clutter.KeyState.RELEASED); return true" >/dev/null; sleep 1
echo "after Escape: $(ev "return global.get_window_actors().map(a => a.meta_window.title + ':' + a.meta_window.has_focus())")"
echo "style=$(gsettings get $NAME style)"
side ${DISC_Y:-181} 4
# narrow window: the sidebar collapses into a back-navigation layout
ev "const w = global.get_window_actors().map(a => a.meta_window).find(m => m.title === 'Aurora Wallpapers'); w.unmaximize(); w.move_resize_frame(false, 400, 40, 420, 720); return true" >/dev/null
sleep 2; sleep 1
shot 09-narrow
ev "return global.get_window_actors().map(a => { const r = a.meta_window.get_frame_rect(); return [a.meta_window.title, r.x, r.y, r.width, r.height]; })"
rss "after browsing every page"
# the main menu: Preferences, About, then Quit in its own section
ev "const w = global.get_window_actors().map(a => a.meta_window).find(m => m.title === 'Aurora Wallpapers'); w.maximize(3); return true" >/dev/null; sleep 2
click 980 77; sleep 1                            # close Preferences if still open
click 1229 100; sleep 1;                        shot 10-main-menu
echo "== state.json"; cat "$XDG_DATA_HOME/linux-aurora-wallpapers/state.json"
echo "== library"; ls -la "$XDG_DATA_HOME/linux-aurora-wallpapers/wallpapers" 2>/dev/null
echo "== cache"; du -sh "$XDG_CACHE_HOME/linux-aurora-wallpapers"/* 2>/dev/null
echo "== nested wallpaper"; gsettings get org.gnome.desktop.background picture-uri
