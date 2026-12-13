#!/usr/bin/env bash
# Runs tests/dbus in isolation: private session bus (dbus-run-session), in-memory GSettings
# (the real wallpaper and settings are never written), temporary XDG folders, and a
# memory-capped systemd scope (2 GB, no swap), started only with >= 4 GB available.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
AVAIL_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
if [ "$AVAIL_KB" -lt $((4 * 1024 * 1024)) ]; then
    echo "Only $((AVAIL_KB / 1024)) MB available, need 4096 MB. Not starting." >&2
    exit 2
fi
TMP=$(mktemp -d "${TMPDIR:-/tmp}/aurora-dbus-test.XXXXXX")
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/share/dbus-1/services" "$TMP/data" "$TMP/cache" "$TMP/config"
cat > "$TMP/share/dbus-1/services/com.jgu.LinuxAuroraWallpapers.service" <<EOF
[D-BUS Service]
Name=com.jgu.LinuxAuroraWallpapers
Exec=$ROOT/app/bin/linux-aurora-wallpapers --gapplication-service
EOF
# compile the schema once outside the scope (the launcher does it on demand too)
"$ROOT/app/bin/linux-aurora-wallpapers" --version >/dev/null

export XDG_DATA_DIRS="$TMP/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export XDG_DATA_HOME="$TMP/data" XDG_CACHE_HOME="$TMP/cache" XDG_CONFIG_HOME="$TMP/config"
export GSETTINGS_BACKEND=memory
systemd-run --user --scope --quiet -p MemoryMax=2G -p MemorySwapMax=0 \
    dbus-run-session -- python3 "$ROOT/tests/dbus/test_dbus_actions.py" "$@"
