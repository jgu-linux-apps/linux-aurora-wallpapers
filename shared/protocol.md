# Aurora Wallpapers – communication contract

Version 1. This file is the contract between the three parts of the project:

- **the app** (`app/`, Python + GTK4/libadwaita) – the only part that downloads photos,
  keeps the library and changes the wallpaper;
- **the GNOME Shell extension** (`extension/`, GJS) – a thin panel menu that sends commands
  and shows the current state; it never downloads, never talks to photo providers and never
  writes the wallpaper itself;
- **the scheduler** (a `systemd --user` timer) – wakes the app once an hour.

The app works fully without the extension. No process runs permanently.

There are three channels, each with one job:

| Need | Channel | Direction |
|---|---|---|
| Commands (next, previous, change now, set) | D-Bus `org.freedesktop.Application.ActivateAction` | extension / timer → app |
| Settings | GSettings schema `com.jgu.LinuxAuroraWallpapers` | both read; app and extension prefs write |
| State to display | `state.json` file | app writes, extension reads |

## 1. Commands: D-Bus

| | |
|---|---|
| Bus | session bus |
| Name | `com.jgu.LinuxAuroraWallpapers` |
| Object path | `/com/jgu/LinuxAuroraWallpapers` |
| Interface | `org.freedesktop.Application` |
| Method | `ActivateAction(s action_name, av parameter, a{sv} platform_data)` |

The app is a `GApplication`. GLib exports its actions on the session bus automatically.
A D-Bus service file (`/usr/share/dbus-1/services/com.jgu.LinuxAuroraWallpapers.service`)
starts the app on demand with `--gapplication-service`. In that mode the app opens no window,
runs the action and exits on its own after it has been idle for a while (GLib keeps a service
alive for about 10 s after start; the app then exits after its own inactivity timeout).

Verified on GLib 2.90 (Ubuntu 26.10), on an isolated bus:

- a call to the method above starts a stopped app and runs the action, without a window;
- `gapplication action com.jgu.LinuxAuroraWallpapers <action>` sends **the same method**
  (`org.freedesktop.Application.ActivateAction`, seen with `dbus-monitor`);
- `org.gtk.Actions.Activate` is a third, separate path that GLib also exports. **It is not
  part of this contract.** Clients must not use it.

### Callers

| Caller | How it calls |
|---|---|
| Extension | `Gio.DBus.session.call(name, path, 'org.freedesktop.Application', 'ActivateAction', …)` |
| Timer | `ExecStart=/usr/bin/gapplication action com.jgu.LinuxAuroraWallpapers scheduled-check` |
| App window | the same `GAction` objects, activated in-process |

Tests must check that the same action gives the same result in `state.json` whichever
caller sends it.

### Actions

| Action | Parameter | Sent by | Meaning |
|---|---|---|---|
| `next` | none | extension, app | Next entry in the history. At the end of the history it works like `change-now`. |
| `previous` | none | extension, app | Previous entry in the history. Never uses the network. |
| `change-now` | none | extension, app | A new photo: from the photo sources, then from the local library if they fail. It can take a few seconds (download): `busy` is `true` until it ends, and the app stays running until then. |
| `set` | `s` – wallpaper id from the library | app (the extension may send ids it read from `state.json`) | Set this wallpaper. |
| `scheduled-check` | none | timer only | Run the schedule check (section 4). Not shown in the extension. |
| `quit` | none | extension, app | Close the app if it runs. Callers send it with the no-auto-start flag, so it never starts the app. |
| `auto-change` | `b` | extension | Turn the daily automatic change on or off: sets `auto-change-enabled` and enables or disables the timer in one call, also when the app was not running. Does not write `state.json`. |

Rules:

- `set` takes a **library id, never a file path**. The app checks that the id exists in its
  library. Unknown ids are rejected and reported in `last_error`. No caller can make the app
  set an arbitrary file as the wallpaper.
- `ActivateAction` returns nothing (an empty tuple). The result of an action is visible only
  in `state.json`. An unknown action name fails with `org.freedesktop.DBus.Error.InvalidArgs`.
- Every action that does slow work (download) holds the application (`g_application_hold` /
  `release`) until it is done, so the service cannot exit in the middle of it.
- Actions are serialized inside the app: there is one app instance on the bus, so two changes
  can never run at the same time.
- `platform_data` is ignored.

## 2. Settings: GSettings `com.jgu.LinuxAuroraWallpapers`

Path `/com/jgu/LinuxAuroraWallpapers/`. Installed by the .deb in
`/usr/share/glib-2.0/schemas/`. The extension looks the schema up with
`Gio.SettingsSchemaSource.get_default().lookup(id, true)`; if it is missing, the app is not
installed and the extension shows only an "Install the app" item.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `auto-change-enabled` | `b` | `false` | Daily automatic change on/off. |
| `change-time` | `s` | `'08:00'` | Local time (HH:MM) of the daily change. |
| `manual-change-satisfies-schedule` | `b` | `true` | A manual change made after today's scheduled moment counts as today's change (section 4). |
| `providers` | `as` | `['wikimedia', 'nasa']` | Photo sources in priority order. Unknown names are ignored. |
| `provider-bing-enabled` | `b` | `false` | Optional Bing photo of the day (personal wallpaper use only). When on, it is used after the `providers` sources, also by the automatic change. |
| `min-width` | `u` | `1920` | Smallest accepted photo width after cropping to the screen shape. |
| `min-height` | `u` | `1080` | Smallest accepted photo height after cropping to the screen shape. |
| `picture-options` | `s` | `'zoom'` | Written to `org.gnome.desktop.background picture-options`. |
| `lockscreen-blur` | `s` | `'strong'` | Blur of that wallpaper on the lock screen: `none`, `light`, `medium`, `strong` (GNOME's own). Applied by the extension, which therefore also runs in the `unlock-dialog` session mode and shows nothing there. |
| `language` | `s` | `'system'` | Language of the app and the panel menu: `system` (the desktop language), `pl`, `en`. Both follow a change at once. |
| `panel-menu-visible` | `b` | `true` | The panel menu is shown. Its Quit item closes the app and sets this to `false`; opening the app (activate) sets it back to `true`. |

Window size and similar UI-only keys live in the same schema but are not part of the contract.

## 3. State: `state.json`

Path: `$XDG_DATA_HOME/linux-aurora-wallpapers/state.json`
(usually `~/.local/share/linux-aurora-wallpapers/state.json`).

- Written only by the app, atomically (temporary file + rename), after every change.
- Read by the extension with a `Gio.FileMonitor`. Readers must ignore unknown keys and must
  accept a missing file (no wallpaper set yet).
- Times are ISO 8601 with the local UTC offset, for example `2026-12-13T08:00:12+01:00`.
- The formal schema is `shared/state.schema.json`.

```json
{
  "version": 1,
  "busy": false,
  "current": {
    "id": "3f9c2a1b7d4e8f60",
    "provider": "local",
    "title": "Fjord at dawn",
    "author": "Jane Doe",
    "license": "CC BY-SA 4.0",
    "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
    "source_url": "https://commons.wikimedia.org/wiki/File:Example.jpg",
    "file": "/home/user/.local/share/linux-aurora-wallpapers/wallpapers/3f9c2a1b7d4e8f60.jpg",
    "width": 3840,
    "height": 2160,
    "set_at": "2026-12-13T08:00:12+01:00",
    "set_by": "scheduled"
  },
  "can_previous": true,
  "can_next": false,
  "last_success": "2026-12-13T08:00:12+01:00",
  "last_scheduled_success": "2026-12-13T08:00:12+01:00",
  "last_scheduled_attempt": "2026-12-13T08:00:03+01:00",
  "last_error": null
}
```

| Field | Meaning |
|---|---|
| `busy` | `true` while an action is running (the extension can show a spinner). |
| `current.thumbnail` | Optional: a small JPEG (560 px) of the current wallpaper for the panel menu, in the app's cache. It may be missing; then show no picture. |
| `current` | The wallpaper the app set last, or `null`. `set_by` is one of `manual`, `next`, `previous`, `change-now`, `scheduled`. |
| `can_previous`, `can_next` | Whether `previous` / `next` will move inside the history. `next` at the end still works (it becomes `change-now`). |
| `last_success` | Last successful change of any kind. |
| `last_scheduled_success` | Last successful change made by `scheduled-check`. |
| `last_scheduled_attempt` | Last run of `scheduled-check` that tried to change the wallpaper, successful or not (used for back-off and diagnostics). |
| `last_error` | `null`, or `{ "code": "...", "message": "...", "at": "..." }` for the last failed action. Cleared by the next successful action. |

Error codes: `unknown-id`, `file-missing`, `library-empty`, `offline`, `providers-failed`,
`apply-failed`.

If the user deletes `state.json`, the app rebuilds it from its library on the next action.

## 4. Schedule

The timer only wakes the app; all decisions are made by `scheduled-check`:

1. If `auto-change-enabled` is `false`: stop.
2. Compute **the last scheduled moment**: today at `change-time` if that time has passed,
   otherwise yesterday at `change-time`. Local time, computed with `GLib.DateTime`, so daylight
   saving changes and time zone changes are handled.
3. If `last_scheduled_success` ≥ the last scheduled moment: stop (today's change is done).
4. If `manual-change-satisfies-schedule` is `true` and the current wallpaper was set by the
   user (`set_by` is not `scheduled`) **after** the last scheduled moment: stop – the user's
   choice counts as today's change. A manual change made **before** that moment never blocks
   the scheduled change.
5. If the last attempt failed and the back-off since `last_scheduled_attempt` has not passed:
   stop.
6. Write `last_scheduled_attempt`, then change the wallpaper (sources in order, then the local
   library). On success write `last_scheduled_success` and `last_success`.

Timer unit: `OnCalendar=hourly`, `Persistent=true`, `OnStartupSec=2min`,
`RandomizedDelaySec=5min`. A calendar timer also fires after resume when its time passed
during sleep. The change therefore happens at most about an hour after the chosen time, or at
the first check after the computer is switched on.

### The timer

`/usr/lib/systemd/user/linux-aurora-wallpapers.timer` (`OnCalendar=hourly`, `Persistent=true`,
`OnStartupSec=2min`, `RandomizedDelaySec=5min`) starts `linux-aurora-wallpapers.service`, a oneshot
that runs `gapplication action com.jgu.LinuxAuroraWallpapers scheduled-check`.

- The app enables the timer (`systemctl --user enable --now`) when `auto-change-enabled` becomes
  `true`, and disables it when it becomes `false`: while the feature is off, nothing wakes up.
- If the key is turned off while the app is not running, the next `scheduled-check` returns
  "disabled" and disables the timer itself. The extension therefore never writes the key itself:
  it sends the `auto-change` action, which starts the app if needed and syncs the timer.
- `AURORA_WALLPAPERS_NO_SYSTEMD=1` turns all `systemctl` calls off (tests).

## 5. Compatibility

- Adding keys to `state.json` or GSettings does not change `version`.
- Renaming or removing a key, an action or an error code, or changing its meaning, raises
  `version`, and the extension must check `version` before reading the rest.
