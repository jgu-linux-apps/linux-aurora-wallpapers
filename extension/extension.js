// SPDX-License-Identifier: GPL-3.0-or-later
// Aurora Wallpapers (aurora-wallpapers@jgu): a menu in the top bar for the Aurora Wallpapers app.
// It is a thin client: it reads state.json (a file monitor, no polling), reads the app's settings
// and sends commands over D-Bus (org.freedesktop.Application.ActivateAction). It never goes online,
// never downloads and never sets the wallpaper itself. Contract: shared/protocol.md.
// Part of the JGu Linux Apps series. Created by: JGu. Supported by Claude.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

import * as Model from './lib/model.js';
import {LockscreenBlur} from './lib/lockscreen.js';

const APP_ID = 'com.jgu.LinuxAuroraWallpapers';
const OBJECT_PATH = '/com/jgu/LinuxAuroraWallpapers';
const PENDING_TIMEOUT_S = 60;      // a command that never shows up in state.json stops blocking the menu

function statePath() {
    return GLib.build_filenamev([GLib.get_user_data_dir(), 'linux-aurora-wallpapers', 'state.json']);
}

export default class AuroraWallpapersExtension extends Extension {
    enable() {
        this._state = null;
        this._pending = false;
        this._callError = false;
        const schema = Gio.SettingsSchemaSource.get_default()?.lookup(APP_ID, true);
        this._settings = schema ? new Gio.Settings({settings_schema: schema}) : null;
        this._t = this._strings();

        this._button = new PanelMenu.Button(0.0, 'Aurora Wallpapers', false);
        this._button.add_child(new St.Icon({
            gicon: Gio.FileIcon.new(this.dir.get_child('icons').get_child('aurora-wallpapers-symbolic.svg')),
            style_class: 'system-status-icon',
        }));
        Main.panel.addToStatusArea(this.uuid, this._button);
        // the extension also runs while the screen is locked (for the blur): no menu there
        this._modeId = Main.sessionMode.connect('updated', () => this._syncMode());
        this._syncMode();

        if (!this._settings) {
            // the app is not installed: the schema comes with it
            this._button.menu.addMenuItem(new PopupMenu.PopupMenuItem(this._t.install, {reactive: false}));
            return;
        }
        if (this._settings.settings_schema.has_key('lockscreen-blur'))
            this._blur = new LockscreenBlur(this._settings);
        this._desktop = new Gio.Settings({schema_id: 'org.gnome.desktop.background'});
        this._desktopId = this._desktop.connect('changed::picture-uri', () => this._render());
        this._buildMenu();
        this._settingsId = this._settings.connect('changed', (s, key) => {
            if (key === 'language')
                this._rebuildMenu();
            else if (key === 'panel-menu-visible')
                this._syncMode();
            else
                this._renderAuto();
        });
        this._openId = this._button.menu.connect('open-state-changed', (m, open) => {
            if (open)
                this._load();         // cheap: one small file, and only when the menu opens
        });
        this._file = Gio.File.new_for_path(statePath());
        this._monitor = this._file.monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, null);
        this._monitor.connect('changed', () => this._scheduleLoad());
        this._load();
    }

    disable() {
        for (const id of ['_debounce', '_pendingTimeout']) {
            if (this[id])
                GLib.source_remove(this[id]);
            this[id] = 0;
        }
        this._monitor?.cancel();
        this._monitor = null;
        if (this._desktopId)
            this._desktop.disconnect(this._desktopId);
        this._desktopId = 0;
        this._desktop = null;
        this._blur?.destroy();
        this._blur = null;
        if (this._modeId)
            Main.sessionMode.disconnect(this._modeId);
        this._modeId = 0;
        if (this._settingsId)
            this._settings.disconnect(this._settingsId);
        this._settingsId = 0;
        this._button?.destroy();
        this._button = null;
        this._settings = this._file = this._state = null;
        this._items = null;
    }

    _strings() {
        const has = this._settings?.settings_schema.has_key('language');
        return Model.STRINGS[Model.pickLanguage(GLib.get_language_names(),
            has ? this._settings.get_string('language') : 'system')];
    }

    _rebuildMenu() {
        // same items, new language
        this._t = this._strings();
        this._button.menu.removeAll();
        this._buildMenu();
    }

    _syncMode() {
        const locked = Main.sessionMode.isLocked;
        const wanted = this._settings?.settings_schema.has_key('panel-menu-visible')
            ? this._settings.get_boolean('panel-menu-visible') : true;
        if (locked || !wanted)
            this._button.menu.close();
        this._button.visible = !locked && wanted;
    }

    // ---- menu --------------------------------------------------------------------------------
    _buildMenu() {
        const menu = this._button.menu;
        const t = this._t;
        this._items = {};

        // the current wallpaper: thumbnail, title, author · licence
        const header = new PopupMenu.PopupBaseMenuItem({activate: false, hover: false, can_focus: false,
            style_class: 'aw-header-item'});
        const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, x_expand: true,
            style_class: 'aw-header'});
        this._items.thumb = new St.Bin({style_class: 'aw-thumb', x_expand: true});
        this._items.title = new St.Label({style_class: 'aw-title', x_expand: true});
        this._items.subtitle = new St.Label({style_class: 'aw-subtitle', x_expand: true});
        this._items.error = new St.Label({style_class: 'aw-error', x_expand: true, visible: false});
        for (const l of [this._items.title, this._items.subtitle, this._items.error])
            l.clutter_text.ellipsize = 3;   // Pango.EllipsizeMode.END
        this._items.subtitle.opacity = 170;  // dimmed text that works on light and dark Shell styles
        box.add_child(this._items.thumb);
        box.add_child(this._items.title);
        box.add_child(this._items.subtitle);
        box.add_child(this._items.error);
        header.add_child(box);
        menu.addMenuItem(header);

        // Previous · Change now · Next
        const row = new PopupMenu.PopupBaseMenuItem({activate: false, hover: false, can_focus: false,
            style_class: 'aw-buttons-item'});
        const buttons = new St.BoxLayout({x_expand: true, style_class: 'aw-buttons'});
        const make = (key, icon, label, action, primary = false) => {
            const b = new St.Button({style_class: `button aw-button${primary ? ' aw-primary' : ''}`,
                can_focus: true, x_expand: true, accessible_name: label});
            const inner = new St.BoxLayout({x_align: Clutter.ActorAlign.CENTER});
            inner.add_child(new St.Icon({icon_name: icon, style_class: 'aw-button-icon'}));
            if (primary)
                inner.add_child(new St.Label({text: label, y_align: Clutter.ActorAlign.CENTER}));
            b.set_child(inner);
            b.connect('clicked', () => this._send(action));
            buttons.add_child(b);
            this._items[key] = b;
        };
        make('previous', 'go-previous-symbolic', t.previous, 'previous');
        make('change', 'media-playlist-shuffle-symbolic', t.change, 'change-now', true);
        make('next', 'go-next-symbolic', t.next, 'next');
        row.add_child(buttons);
        menu.addMenuItem(row);

        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._items.auto = new PopupMenu.PopupSwitchMenuItem(t.auto, false);
        this._items.autoLine = new St.Label({style_class: 'aw-auto-line', y_align: Clutter.ActorAlign.CENTER});
        this._items.autoLine.opacity = 150;
        this._items.auto.insert_child_at_index(this._items.autoLine, 2);
        this._items.auto.connect('toggled', (item, on) => this._send('auto-change', new GLib.Variant('b', on)));
        menu.addMenuItem(this._items.auto);

        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._items.source = menu.addAction(t.source, () => {
            if (this._view?.sourceUrl)
                Gio.AppInfo.launch_default_for_uri(this._view.sourceUrl, null);
        });
        menu.addAction(t.open, () => {
            const app = Shell.AppSystem.get_default().lookup_app(`${APP_ID}.desktop`);
            app?.activate();
        });
        // always active: closes the app (if it runs; never starts it) and hides this menu until the app
        // is opened again
        this._items.quit = menu.addAction(t.quit, () => this._quit());
        this._renderAuto();
        this._render();
    }

    _quit() {
        this._send('quit', null, false);
        if (this._settings?.settings_schema.has_key('panel-menu-visible'))
            this._settings.set_boolean('panel-menu-visible', false);
        else
            this._button.visible = false;
    }

    _render() {
        if (!this._items)
            return;
        const v = this._view = Model.describe(this._state, this._t,
            {pending: this._pending, callError: this._callError,
                desktopUri: this._desktop?.get_string('picture-uri') ?? null});
        const it = this._items;
        it.title.text = v.title;
        it.subtitle.text = v.subtitle;
        it.subtitle.visible = Boolean(v.subtitle);
        it.error.text = v.error ?? '';
        it.error.visible = Boolean(v.error);
        const thumb = v.thumbnail && GLib.file_test(v.thumbnail, GLib.FileTest.EXISTS) ? v.thumbnail : null;
        it.thumb.visible = Boolean(thumb);
        if (thumb)
            it.thumb.style = `background-image: url("file://${thumb}");`;
        it.previous.reactive = v.canPrevious;
        it.next.reactive = v.canNext;
        it.change.reactive = v.canChange;
        for (const key of ['previous', 'next', 'change'])
            it[key].opacity = it[key].reactive ? 255 : 110;
        it.source.visible = Boolean(v.sourceUrl);
    }

    _renderAuto() {
        if (!this._items)
            return;
        const on = this._settings.get_boolean('auto-change-enabled');
        this._items.auto.setToggleState(on);
        this._items.autoLine.text = Model.autoLine(on, this._settings.get_string('change-time'), this._t);
    }

    // ---- state.json ----------------------------------------------------------------------------
    _scheduleLoad() {
        if (this._debounce)
            GLib.source_remove(this._debounce);
        this._debounce = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 200, () => {
            this._debounce = 0;
            this._load();
            return GLib.SOURCE_REMOVE;
        });
    }

    _load() {
        const file = this._file;
        file.load_contents_async(null, (f, res) => {
            if (file !== this._file)
                return;                                 // disabled meanwhile
            let state = null;
            try {
                const [, bytes] = f.load_contents_finish(res);
                state = Model.parseState(new TextDecoder().decode(bytes));
            } catch {
                state = null;                           // no state.json yet: nothing set so far
            }
            const before = JSON.stringify(this._state);
            this._state = state;
            if (this._pending && JSON.stringify(state) !== before && !state?.busy)
                this._setPending(false);                // the answer to our command arrived
            this._render();
        });
    }

    // ---- commands --------------------------------------------------------------------------------
    _send(action, param = null, autoStart = true) {
        if (action !== 'auto-change' && action !== 'quit')
            this._setPending(true);
        this._callError = false;
        Gio.DBus.session.call(APP_ID, OBJECT_PATH, 'org.freedesktop.Application', 'ActivateAction',
            new GLib.Variant('(sava{sv})', [action, param ? [param] : [], {}]),
            null, autoStart ? Gio.DBusCallFlags.NONE : Gio.DBusCallFlags.NO_AUTO_START, 120000, null,
            (conn, res) => {
                try {
                    conn.call_finish(res);
                    if (action === 'previous')
                        this._setPending(false);    // local and quick: done when the call returns
                    this._scheduleLoad();
                } catch (e) {
                    if (action === 'quit')
                        return;             // the app closing its end of the call is the expected answer
                    console.warn(`Aurora Wallpapers: ${action} failed: ${e.message}`);
                    this._callError = true;
                    this._setPending(false);
                    this._renderAuto();             // the switch goes back to the real setting
                }
                this._render();
            });
        this._render();
    }

    _setPending(on) {
        this._pending = on;
        if (this._pendingTimeout)
            GLib.source_remove(this._pendingTimeout);
        this._pendingTimeout = on ? GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, PENDING_TIMEOUT_S, () => {
            this._pendingTimeout = 0;
            this._pending = false;
            this._render();
            return GLib.SOURCE_REMOVE;
        }) : 0;
    }
}
