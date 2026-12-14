#!/usr/bin/env bash
# Runs the app in a headless, nested GNOME Shell that cannot touch the real session:
#  - its own D-Bus session bus (dbus-run-session);
#  - its own config/data/cache dirs, so GSettings (wallpaper included) stays in the test folder;
#  - a memory-capped systemd scope (2 GB, no swap), started only with >= 4 GB available.
# Usage: tools/nested/run.sh OUTDIR          (COLOR_SCHEME=prefer-light for the light theme,
#        SCENARIO=extension for the panel menu)
# Screenshots land in OUTDIR/shots.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
OUT=${1:?output dir}
AVAIL_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
if [ "$AVAIL_KB" -lt $((4 * 1024 * 1024)) ]; then
    echo "Only $((AVAIL_KB / 1024)) MB available, need 4096 MB. Not starting." >&2
    exit 2
fi
rm -rf "$OUT"
mkdir -p "$OUT"/{config,data,cache,state,shots,samples}
OUT=$(cd "$OUT" && pwd)
RUNTIME=$(mktemp -d "/run/user/$(id -u)/aw-test.XXXXXX")   # Wayland socket path must stay short
chmod 700 "$RUNTIME"
mkdir -p "$OUT/data/gnome-shell/extensions"
cp -r "$HERE/aw-test-helper@jgu" "$OUT/data/gnome-shell/extensions/"
cp -r "$ROOT/extension" "$OUT/data/gnome-shell/extensions/aurora-wallpapers@jgu"
# a do-nothing stand-in for another wallpaper extension, so the conflict banner has a running one
STUB="$OUT/data/gnome-shell/extensions/randomwallpaper@iflow.space"
mkdir -p "$STUB"
echo '{"uuid": "randomwallpaper@iflow.space", "name": "Random Wallpaper (test stub)", "description": "Test stub", "shell-version": ["51"]}' > "$STUB/metadata.json"
echo 'export default class Stub { enable() {} disable() {} }' > "$STUB/extension.js"
SCENARIO=${SCENARIO:-inner}            # inner: the app window; extension: the panel menu
python3 "$HERE/make_sample_photos.py" "$OUT/samples" >/dev/null
"$ROOT/app/bin/linux-aurora-wallpapers" --version >/dev/null          # compiles the schema into build/
trap 'for _ in 1 2 3 4 5; do rm -rf "$RUNTIME" 2>/dev/null && break; sleep 1; done' EXIT
systemd-run --user --scope --quiet -p MemoryMax=2G -p MemorySwapMax=0 \
    env -u WAYLAND_DISPLAY -u DISPLAY \
    XDG_CONFIG_HOME="$OUT/config" XDG_DATA_HOME="$OUT/data" XDG_CACHE_HOME="$OUT/cache" \
    XDG_STATE_HOME="$OUT/state" XDG_RUNTIME_DIR="$RUNTIME" \
    dbus-run-session -- bash "$HERE/$SCENARIO.sh" "$OUT" "$ROOT"
