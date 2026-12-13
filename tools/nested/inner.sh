#!/usr/bin/env bash
# Runs inside the private D-Bus session started by run.sh. Do not run directly.
set -uo pipefail
OUT=$1; ROOT=$2
APP="$ROOT/app/bin/linux-aurora-wallpapers"
NAME=com.jgu.LinuxAuroraWallpapers
export GSETTINGS_SCHEMA_DIR="$ROOT/build/schemas"
export AURORA_WALLPAPERS_LANG=${AURORA_WALLPAPERS_LANG:-pl}
export NO_AT_BRIDGE=1 GTK_A11Y=none    # the nested session has no AT-SPI registry

gsettings set org.gnome.shell disable-user-extensions false
# a wallpaper extension that is "enabled" (not installed) so the conflict banner shows
gsettings set org.gnome.shell enabled-extensions "['aw-test-helper@jgu', 'randomwallpaper@iflow.space']"
gsettings set org.gnome.desktop.interface color-scheme "${COLOR_SCHEME:-prefer-dark}"
gsettings set $NAME window-maximized true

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

# library with the sample photos, two favorites
python3 - "$OUT/samples" <<'PY'
import os, sys
sys.path.insert(0, os.path.join(os.environ["GSETTINGS_SCHEMA_DIR"], "..", "..", "app"))
from aurora_wallpapers import paths
from aurora_wallpapers.library import Library
lib = Library(paths.data_dir())
ids = [lib.import_file(os.path.join(sys.argv[1], f)).id for f in sorted(os.listdir(sys.argv[1]))]
lib.set_favorite(ids[0], True); lib.set_favorite(ids[3], True)
open(os.path.join(os.environ["XDG_DATA_HOME"], "ids"), "w").write("\n".join(ids))
PY

export WAYLAND_DISPLAY=$(ls "$XDG_RUNTIME_DIR" | grep -E '^wayland-[0-9]+$' | head -1)
GDK_BACKEND=wayland "$APP" > "$OUT/app.log" 2>&1 &
sleep 4
gapplication action $NAME set "'$(sed -n 2p "$XDG_DATA_HOME/ids")'"
gapplication action $NAME change-now
sleep 3
ev "return global.get_window_actors().map(a => { const r = a.meta_window.get_frame_rect(); return [a.meta_window.title, r.x, r.y, r.width, r.height]; })"
shot 01-library
click 900 650; sleep 0.5       # focus the window first (the first click only focuses it)
click ${TILE_X:-440} ${TILE_Y:-215}
sleep 3
shot 02-preview
click ${SIDE_X:-110} ${SIDE_Y:-140}     # sidebar: Favorites
sleep 2
shot 03-favorites
echo "== state.json"; cat "$XDG_DATA_HOME/linux-aurora-wallpapers/state.json"
echo "== nested wallpaper"; gsettings get org.gnome.desktop.background picture-uri
