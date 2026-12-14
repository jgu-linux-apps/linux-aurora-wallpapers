#!/usr/bin/env bash
# Panel menu scenario, inside the private D-Bus session started by run.sh (SCENARIO=extension).
# Offline: no photo sources, only sample photos imported into the test library. The app is not
# started by hand: the extension's first command starts it through D-Bus activation, as in real use.
set -uo pipefail
OUT=$1; ROOT=$2
APP="$ROOT/app/bin/linux-aurora-wallpapers"
NAME=com.jgu.LinuxAuroraWallpapers
UUID=aurora-wallpapers@jgu
export GSETTINGS_SCHEMA_DIR="$ROOT/build/schemas"
export AURORA_WALLPAPERS_LANG=pl AURORA_WALLPAPERS_NO_SYSTEMD=1
export LANGUAGE=pl LANG=pl_PL.UTF-8
STATE="$XDG_DATA_HOME/linux-aurora-wallpapers/state.json"

# D-Bus activation of the app in this private bus (the .deb installs the same file system-wide)
mkdir -p "$XDG_DATA_HOME/dbus-1/services"
cat > "$XDG_DATA_HOME/dbus-1/services/$NAME.service" <<SVC
[D-BUS Service]
Name=$NAME
Exec=/usr/bin/env GSETTINGS_SCHEMA_DIR=$GSETTINGS_SCHEMA_DIR AURORA_WALLPAPERS_NO_SYSTEMD=1 AURORA_WALLPAPERS_LANG=pl $APP --gapplication-service
SVC
gdbus call --session -d org.freedesktop.DBus -o /org/freedesktop/DBus -m org.freedesktop.DBus.ReloadConfig >/dev/null

# a library of sample photos, no sources: everything stays offline
PYTHONPATH="$ROOT/app" python3 - "$XDG_DATA_HOME/linux-aurora-wallpapers" "$OUT/samples" <<'PY'
import os, sys
from aurora_wallpapers.library import Library
lib = Library(sys.argv[1])
for name in sorted(os.listdir(sys.argv[2]))[:5]:
    lib.import_file(os.path.join(sys.argv[2], name))
lib.close()
PY
gsettings set $NAME providers "[]"
gsettings set $NAME change-time "'07:00'"
gsettings set org.gnome.shell disable-user-extensions false
gsettings set org.gnome.shell enabled-extensions "['aw-test-helper@jgu', '$UUID']"
gsettings set org.gnome.desktop.interface color-scheme "${COLOR_SCHEME:-prefer-dark}"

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
EXT="const e = Main.extensionManager.lookup('$UUID'); const x = e?.stateObj;"
# centre of an actor, in screen coordinates: "x y"
at() { ev "$EXT const a = $1; const [px, py] = a.get_transformed_position(); const [w, h] = a.get_transformed_size(); return Math.round(px + w / 2) + ' ' + Math.round(py + h / 2)" | tr -d '"'; }
open_menu() { click $(at "x._button"); sleep 1; }
wait_idle() { for _ in $(seq 40); do grep -q '"busy": false' "$STATE" 2>/dev/null && break; sleep 0.5; done; sleep 1; }
ev "Main.overview.hide(); return true" >/dev/null
sleep 2
echo "extension: $(ev "$EXT return [e?.state, e?.error ? String(e.error) : null]")"

open_menu;                                   shot 01-menu-empty
click $(at "x._items.change"); wait_idle;    shot 02-after-change-now
click $(at "x._items.change"); wait_idle
click $(at "x._items.previous"); wait_idle;  shot 03-after-previous
echo "set_by after previous: $(python3 -c "import json;print(json.load(open('$STATE'))['current']['set_by'])")"
running() { gdbus call --session -d org.freedesktop.DBus -o /org/freedesktop/DBus -m org.freedesktop.DBus.NameHasOwner $NAME; }
echo "app running: $(running), quit sensitive: $(ev "$EXT return x._items.quit.sensitive")"
click $(at "x._items.quit"); sleep 2
echo "after Quit: app running: $(running), menu shown: $(ev "$EXT return x._button.visible"), key: $(gsettings get $NAME panel-menu-visible)"
# opening the app brings the menu back (D-Bus activation, as from the app grid)
gdbus call --session -d $NAME -o /com/jgu/LinuxAuroraWallpapers -m org.freedesktop.Application.Activate '{}' >/dev/null; sleep 4
echo "after opening the app: menu shown: $(ev "$EXT return x._button.visible"), quit sensitive while not running too:"
gdbus call --session -d $NAME -o /com/jgu/LinuxAuroraWallpapers -m org.freedesktop.Application.ActivateAction quit '[]' '{}' >/dev/null 2>&1; sleep 2
echo "  app running: $(running), quit sensitive: $(ev "$EXT return x._items.quit.sensitive")"
open_menu
click $(at "x._items.auto"); sleep 3
echo "auto-change-enabled after switch: $(gsettings get $NAME auto-change-enabled)"
open_menu;                                   shot 04-auto-on
ev "$EXT x._button.menu.close(); return true" >/dev/null
gsettings set org.gnome.desktop.interface color-scheme prefer-light; sleep 2
open_menu;                                   shot 05-light
ev "$EXT x._button.menu.close(); return true" >/dev/null; sleep 1
ev "$EXT return x._button.get_transformed_position()" ; shot 06-panel
# the language setting: the menu switches at once
labels() { ev "$EXT return [x._t.change, x._items.quit.label.text, x._items.auto.label.text]"; }
echo "menu texts ($(gsettings get $NAME language)): $(labels)"
gsettings set $NAME language en; sleep 2
echo "menu texts (en): $(labels)"
open_menu;                                   shot 06b-english
ev "$EXT x._button.menu.close(); return true" >/dev/null; sleep 1
gsettings set $NAME language system; sleep 2
# the lock screen: GNOME's own blur, then "medium" from the app's setting
lockinfo() { ev "const d = Main.screenShield._dialog; return {locked: Main.sessionMode.isLocked, menuVisible: Main.extensionManager.lookup('$UUID').stateObj._button.visible, blur: d ? [...d._backgroundGroup].map(w => { const e = w.get_effect('blur'); return e ? [e.enabled, Math.round(e.radius), e.brightness] : null; }) : null}"; }
ev "Main.screenShield.lock(false); return true" >/dev/null; sleep 4
echo "locked, strong: $(lockinfo)"; shot 07-lock-strong
gsettings set $NAME lockscreen-blur medium; sleep 2
echo "locked, medium: $(lockinfo)"; shot 08-lock-medium
gsettings set $NAME lockscreen-blur none; sleep 2
echo "locked, none: $(lockinfo)"; shot 09-lock-none
echo "== state.json"; cat "$STATE"
echo "== shell log (extension)"; grep -i -E "aurora|JS ERROR|TypeError|ReferenceError" "$OUT/shell.log" | head -20
