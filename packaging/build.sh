#!/usr/bin/env bash
# Builds dist/linux-aurora-wallpapers_<version>_all.deb after running the unit tests.
# Usage: packaging/build.sh            (version from app/aurora_wallpapers/__init__.py)
set -euo pipefail
cd "$(dirname "$0")/.."
PKG=linux-aurora-wallpapers
APP_ID=com.jgu.LinuxAuroraWallpapers
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' app/aurora_wallpapers/__init__.py)
[ -n "$VERSION" ] || { echo "No VERSION in app/aurora_wallpapers/__init__.py" >&2; exit 1; }
# REVISION=2 packaging/build.sh → 0.0.5-2: a rebuilt test package of the same version (apt sees an upgrade)
DEBVER="$VERSION${REVISION:+-$REVISION}"
grep -q "<release version=\"$VERSION\"" app/data/$APP_ID.metainfo.xml \
    || { echo "metainfo has no <release> for $VERSION" >&2; exit 1; }

echo "== unit tests"
(cd tests/app && python3 -m unittest discover -s . -t . -q)
echo "== checks"
glib-compile-schemas --strict --dry-run app/data
desktop-file-validate app/data/$APP_ID.desktop
appstreamcli validate --no-net app/data/$APP_ID.metainfo.xml >/dev/null
gjs -m tests/extension/test_model.js

ROOT=$(mktemp -d)
trap 'rm -rf "$ROOT"' EXIT
SHARE="$ROOT/usr/share"
install -d "$ROOT/DEBIAN" "$ROOT/usr/bin" "$SHARE/$PKG" "$SHARE/applications" "$SHARE/metainfo" \
    "$SHARE/glib-2.0/schemas" "$SHARE/dbus-1/services" "$SHARE/doc/$PKG"
cp -r app/aurora_wallpapers "$SHARE/$PKG/"
mkdir -p "$SHARE/$PKG/app" && mv "$SHARE/$PKG/aurora_wallpapers" "$SHARE/$PKG/app/"
find "$SHARE/$PKG" -name __pycache__ -prune -exec rm -rf {} +
install -m 755 app/bin/$PKG "$ROOT/usr/bin/$PKG"
install -m 644 app/data/$APP_ID.desktop "$SHARE/applications/"
install -m 644 app/data/$APP_ID.metainfo.xml "$SHARE/metainfo/"
install -m 644 app/data/$APP_ID.gschema.xml "$SHARE/glib-2.0/schemas/"
install -m 644 app/data/$APP_ID.service "$SHARE/dbus-1/services/"
install -D -m 644 app/data/systemd/$PKG.timer "$ROOT/usr/lib/systemd/user/$PKG.timer"
install -D -m 644 app/data/systemd/$PKG.service "$ROOT/usr/lib/systemd/user/$PKG.service"
(cd app/data/icons && find hicolor -name '*.svg' | while read -r f; do
    install -D -m 644 "$f" "$SHARE/icons/$f"; done)
# the panel menu extension (the user turns it on in Extensions; it needs no setup)
EXT_DIR="$SHARE/gnome-shell/extensions/aurora-wallpapers@jgu"
install -d "$EXT_DIR/lib" "$EXT_DIR/icons"
install -m 644 extension/extension.js extension/stylesheet.css "$EXT_DIR/"
install -m 644 extension/lib/*.js "$EXT_DIR/lib/"
install -m 644 extension/icons/*.svg "$EXT_DIR/icons/"
sed "s/\"version-name\": \"[^\"]*\"/\"version-name\": \"$VERSION\"/" extension/metadata.json > "$EXT_DIR/metadata.json"
install -m 644 README.md "$SHARE/doc/$PKG/"
install -m 644 LICENSE "$SHARE/doc/$PKG/copyright"
install -m 644 shared/protocol.md "$SHARE/doc/$PKG/"
chmod -R u=rwX,go=rX "$SHARE"

SIZE=$(du -sk "$ROOT/usr" | awk '{print $1}')
cat > "$ROOT/DEBIAN/control" <<CTL
Package: $PKG
Version: $DEBVER
Section: graphics
Priority: optional
Architecture: all
Installed-Size: $SIZE
Maintainer: JGu <jaroslawguza83@gmail.com>
Homepage: https://github.com/jgu-linux-apps/$PKG
Depends: python3 (>= 3.12), python3-gi, gir1.2-glib-2.0, gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.7), gir1.2-gdkpixbuf-2.0, gir1.2-soup-3.0, libglib2.0-bin
Recommends: gnome-shell (>= 50)
Description: Aurora Wallpapers – photos as your GNOME wallpaper
 Keeps a library of high-resolution photos and sets them as the GNOME desktop
 and lock screen wallpaper. Every photo keeps its author, license and source.
 Favorites, history, previous / next wallpaper. Light and dark Aurora theme,
 Polish and English. No background process: the app starts on demand.
 Photos are not part of the package and keep the license of their authors.
CTL
cat > "$ROOT/DEBIAN/postinst" <<'SH'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
  command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true
  command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
fi
exit 0
SH
chmod 755 "$ROOT/DEBIAN/postinst"
mkdir -p dist
OUT="dist/${PKG}_${DEBVER}_all.deb"
dpkg-deb --root-owner-group --build "$ROOT" "$OUT" >/dev/null
echo "$OUT"
