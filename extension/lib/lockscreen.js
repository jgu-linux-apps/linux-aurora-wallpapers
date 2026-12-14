// SPDX-License-Identifier: GPL-3.0-or-later
// The blur of the wallpaper on the lock screen. GNOME Shell 51 always shows the desktop wallpaper
// there, with a fixed strong blur (unlockDialog.js: radius 90, brightness 0.65). This wraps the
// method that sets those values, so the level chosen in the app ("lockscreen-blur") is used.
// Nothing else on the lock screen is touched.
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as UnlockDialog from 'resource:///org/gnome/shell/ui/unlockDialog.js';

import * as Model from './model.js';

export class LockscreenBlur {
    constructor(settings) {
        this._settings = settings;
        const proto = UnlockDialog.UnlockDialog.prototype;
        this._original = proto._updateBackgroundEffects;
        const self = this;
        proto._updateBackgroundEffects = function () {
            self._original.call(this);
            self._apply(this);
        };
        this._changedId = settings.connect('changed::lockscreen-blur', () => this._refresh());
        this._refresh();            // the screen may be locked right now
    }

    destroy() {
        if (this._original)
            UnlockDialog.UnlockDialog.prototype._updateBackgroundEffects = this._original;
        this._original = null;
        if (this._changedId)
            this._settings.disconnect(this._changedId);
        this._changedId = 0;
        this._refresh();            // back to GNOME's own values on an open lock screen
        this._settings = null;
    }

    _apply(dialog) {
        if (!this._settings)
            return;
        const level = Model.blurFor(this._settings.get_string('lockscreen-blur'));
        const scale = St.ThemeContext.get_for_stage(global.stage).scale_factor;
        for (const widget of dialog._backgroundGroup ?? []) {
            const effect = widget.get_effect('blur');
            if (!effect)
                continue;
            effect.enabled = level !== null;
            if (level)
                effect.set({radius: level[0] * scale, brightness: level[1]});
        }
    }

    _refresh() {
        Main.screenShield?._dialog?._updateBackgroundEffects?.();
    }
}
