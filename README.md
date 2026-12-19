# Linux Aurora Wallpapers

Photos as your GNOME desktop wallpaper, with the author, license and source of every photo.
Part of the free **JGu Linux Apps** series for Ubuntu GNOME.

> Status: **0.1.1**, the first stable version. Wikimedia Commons, NASA and the optional Bing
> source, the daily automatic change, the panel menu and the lock screen blur.

## Features

- **Discover**: the Wikimedia Commons picture of the day, featured photos from Wikimedia Commons
  and NASA, search, and filters for shape (landscape, panorama), resolution and source.
- **Daily**: the pictures of the day of the last two weeks.
- **Sources**: Wikimedia Commons (featured pictures by topic) and the NASA Image and Video Library
  (Earth, nebulae, galaxies, auroras, Mars, James Webb), each with its own search; optionally the
  **Bing** photo of the day in 4K (off by default: Microsoft allows it only as your own wallpaper).
- Only photos that stay sharp on your screen after cropping are offered (1920×1080 or more by
  default; never scaled up). Every photo keeps its author, license and source link.
- Preview with **Set as wallpaper**, **Download** and **Favorite**.
- **Change now** (Ctrl+R) picks a new photo from the sources; offline it uses your library.
- Library: favorites, downloads, history, and your own photos (the **+** button or Ctrl+O; the
  originals are not touched).
- Set as wallpaper for the desktop and the lock screen (one picture on all monitors).
- A banner when another **active** extension also changes the wallpaper, with a button to turn it
  off (after you confirm). A wallpaper changed by another program is shown as such.
- **Lock screen**: GNOME shows your wallpaper there, blurred; choose sharp, slightly blurred,
  blurred or strongly blurred (GNOME's own). The panel menu extension applies it.
- Preferences: automatic change time, photo sources, minimum resolution, position, lock screen,
  disk space, the style and the language (system, Polish or English; the panel menu follows it).
- Downloads that survive a bad connection: busy sources are retried after the time they ask for,
  cut downloads resume where they stopped, and incomplete files are never used.
- A cache for source answers and previews (about 300 MB at most): browsing is faster, and works
  with older results when offline. **Preferences → Disk space** shows the space used and clears it.
- Downloaded photos stay within a limit (2 GB by default; from 300 MB, or a limit of your own): the
  least recently used go first.
  Favorites, your own photos, the current wallpaper and the last five of the history are kept.
- No background process. The app exports its actions over D-Bus and is started on demand.

- **Daily automatic change** at the time you choose (Preferences → Automatic change). A systemd
  user timer checks once an hour and changes the wallpaper once a day; after the computer was off
  or asleep it catches up soon after start. When the sources fail it tries again later (50 min,
  then longer, at most 6 h). A wallpaper you set yourself after the chosen time counts as that
  day's change (can be turned off). With automatic change off, the timer is off too.
- **Panel menu** (the GNOME Shell extension "Aurora Wallpapers", included in the package): the
  current wallpaper with its author and licence, **Previous**, **Change now** and **Next**, the
  daily change switch, links to the photo page and the app, and **Quit**, which closes the app and
  hides the menu until you open the app again. It runs no process of its own and never goes
  online: it reads the app's state file and sends the app commands over D-Bus.
- Three styles: **Black** (default), **Aurora** (the series' colours, light or dark as the system)
  and **System** (plain GNOME look).

## Install

Download `linux-aurora-wallpapers_<version>_all.deb` from
[Releases](https://github.com/jgu-linux-apps/linux-aurora-wallpapers/releases) and install it:

```bash
sudo apt install ./linux-aurora-wallpapers_0.1.1_all.deb
```

Requirements: Ubuntu 24.04 or newer with GNOME (tested on Ubuntu 26.10, GNOME 51), Python 3.12+,
GTK 4, libadwaita 1.7+ and libsoup 3.

Turn the panel menu on once (log out and in after the first install, so GNOME Shell sees it):

```bash
gnome-extensions enable aurora-wallpapers@jgu
```

Before removing the package, turn automatic change off (Preferences), so the timer is disabled.

## Where the data lives

| What | Where |
|---|---|
| Photos and the library database | `~/.local/share/linux-aurora-wallpapers/` |
| State read by the panel extension | `~/.local/share/linux-aurora-wallpapers/state.json` |
| Thumbnails, previews, source answers, unfinished downloads (can be deleted) | `~/.cache/linux-aurora-wallpapers/` |
| Settings | GSettings `com.jgu.LinuxAuroraWallpapers` |

## Architecture

Three parts, each with one job: the app (Python, GTK4/libadwaita) does all the work; the GNOME
Shell extension (from 0.0.6) only sends commands and shows the state; a `systemd --user` timer
(from 0.0.5) wakes the app once an hour. The contract between them is in
[shared/protocol.md](shared/protocol.md).

```
app/        the application (aurora_wallpapers package, launcher, data files, icons)
extension/  the GNOME Shell extension: the panel menu (from 0.0.6)
shared/     the communication contract and the state.json schema
tests/      unit tests (tests/app, tests/extension) and the isolated D-Bus contract test (tests/dbus)
packaging/  build script for the .deb
tools/      icon generator
```

## Development

```bash
app/bin/linux-aurora-wallpapers          # run from the source tree (compiles the schema into build/)
(cd tests/app && python3 -m unittest discover -s . -t .)
gjs -m tests/extension/test_model.js     # the panel menu logic
tests/run-dbus-tests.sh                  # private bus, in-memory settings, memory-limited scope
packaging/build.sh                       # tests + checks + dist/linux-aurora-wallpapers_<version>_all.deb
tools/nested/run.sh OUT                  # the app in a nested GNOME Shell, with screenshots
                                         # (SCENARIO=extension for the panel menu)
python3 tools/make_icons.py              # regenerate the icons
```

## Version history

- **0.1.1** – the first published release of the stable version: Wikimedia Commons, NASA and the
  optional Bing photo of the day in 4K, the daily automatic change, the panel menu with Quit, the
  lock screen blur, the language choice (Polish or English) and disk limits. Same app as 0.1.0;
  the release package is now built by GitHub Actions.
- **0.1.0** – the first stable version: Wikimedia Commons, NASA and the optional Bing photo of
  the day in 4K, the daily automatic change, the panel menu with Quit, the lock screen blur, the
  language choice (Polish or English) and disk limits. Not published as a release (its release
  build failed); see 0.1.1.
- **0.0.8** – language choice in Preferences (system, Polish, English) for the app and the panel
  menu; Quit in the app menu and in the panel menu; pictures decoded off the main thread and kept
  in memory within a size limit; disk limits of 300 MB and 500 MB and a limit of your own.
- **0.0.7** – optional Bing source, lock screen blur, turning off a conflicting extension, wallpaper
  changed outside the app detected; conflicts count only extensions GNOME Shell reports active.
  Openverse was dropped: outside Wikimedia it only offers pictures too small for a wallpaper.
- **0.0.6** – the panel menu (GNOME Shell extension): current wallpaper, previous / change now /
  next, daily change switch; the result of the last daily check in Preferences.
- **0.0.5** – daily automatic change with a systemd user timer (on only while the feature is on),
  styles Black (default), Aurora and System.
- **0.0.4** – downloads and cache: polite retries (Retry-After), resumed downloads, cached source
  answers and previews with offline fallback, disk limit for downloaded photos, disk space settings.
- **0.0.3** – new window after the approved design (Discover, Daily, Favorites, Downloads, History,
  source pages, status bar), Wikimedia Commons and NASA as photo sources with search and filters,
  downloads with author and license, preferences, dark style by default.
- **0.0.2** – first app: library of your own photos, preview with author and license, favorites,
  history, set as wallpaper (desktop and lock screen), previous / next / change now, D-Bus actions
  for the future panel extension and timer, conflict warning, Aurora theme, Polish and English.
- **0.0.1** – technical audit and architecture (no code).

## License

Freeware License (No Modifications) – see [LICENSE](LICENSE). Photos are not part of the
software and keep the license of their authors.

Created by JGu. Supported by Claude.
