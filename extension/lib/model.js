// SPDX-License-Identifier: GPL-3.0-or-later
// What the panel menu shows, worked out from state.json and the app's settings.
// Pure functions only (no Shell imports), so they can be tested with plain gjs.

export const STATE_VERSION = 1;

export const STRINGS = {
    pl: {
        none: 'Brak tapety – kliknij „Zmień teraz”',
        busy: 'Zmieniam tapetę…',
        previous: 'Poprzednia',
        change: 'Zmień teraz',
        next: 'Następna',
        auto: 'Codzienna zmiana',
        autoAt: 'codziennie o {time}',
        autoOff: 'wyłączona',
        open: 'Otwórz Aurora Wallpapers',
        quit: 'Zakończ',
        source: 'Strona zdjęcia i licencja',
        install: 'Zainstaluj aplikację Aurora Wallpapers',
        notRunning: 'Aplikacja nie odpowiada',
        outside: 'Tapetę zmieniono poza aplikacją',
        errors: {
            'unknown-id': 'Nie ma takiego zdjęcia w bibliotece',
            'file-missing': 'Brak pliku zdjęcia',
            'library-empty': 'Biblioteka jest pusta',
            'offline': 'Brak internetu',
            'providers-failed': 'Źródła zdjęć nie odpowiadają',
            'apply-failed': 'Nie udało się ustawić tapety',
        },
    },
    en: {
        none: 'No wallpaper yet – click “Change now”',
        busy: 'Changing the wallpaper…',
        previous: 'Previous',
        change: 'Change now',
        next: 'Next',
        auto: 'Daily change',
        autoAt: 'every day at {time}',
        autoOff: 'off',
        open: 'Open Aurora Wallpapers',
        quit: 'Quit',
        source: 'Photo page and licence',
        install: 'Install the Aurora Wallpapers app',
        notRunning: 'The app does not answer',
        outside: 'The wallpaper was changed outside the app',
        errors: {
            'unknown-id': 'No such photo in the library',
            'file-missing': 'The photo file is missing',
            'library-empty': 'The library is empty',
            'offline': 'No internet connection',
            'providers-failed': 'The photo sources do not answer',
            'apply-failed': 'Could not set the wallpaper',
        },
    },
};

/** 'pl' or 'en' from the list GLib.get_language_names() returns. */
export function pickLanguage(names, choice = 'system') {
    if (choice === 'pl' || choice === 'en')
        return choice;     // the app's "language" setting
    return names.some(n => n.startsWith('pl')) ? 'pl' : 'en';
}

/** The parsed state, or null when the text is not a state this extension understands. */
export function parseState(text) {
    let data;
    try {
        data = JSON.parse(text);
    } catch {
        return null;
    }
    if (!data || typeof data !== 'object' || data.version !== STATE_VERSION)
        return null;
    return data;
}

/**
 * What to show. state: parsed state.json or null; pending: a command was sent and its answer is
 * not in state.json yet; callError: the last D-Bus call failed.
 */
export function describe(state, t, {pending = false, callError = false, desktopUri = null} = {}) {
    const cur = state?.current ?? null;
    const busy = pending || Boolean(state?.busy);
    const view = {
        title: cur ? cur.title || '—' : t.none,
        subtitle: '',
        thumbnail: cur?.thumbnail ?? null,
        sourceUrl: cur?.source_url ?? null,
        busy,
        canPrevious: !busy && Boolean(state?.can_previous),
        canNext: !busy && Boolean(cur),
        canChange: !busy,
        error: null,
    };
    if (cur)
        view.subtitle = [cur.author, cur.license].filter(Boolean).join(' · ');
    if (cur && !busy && isOutside(cur.file, desktopUri))
        view.subtitle = t.outside;
    if (busy)
        view.subtitle = t.busy;
    if (callError)
        view.error = t.notRunning;
    else if (!busy && state?.last_error)
        view.error = t.errors[state.last_error.code] ?? state.last_error.message ?? null;
    return view;
}

/** True when the desktop shows another picture than the app set last (file path vs file:// URI). */
export function isOutside(file, uri) {
    if (!file || !uri || !uri.startsWith('file://'))
        return Boolean(file && uri);
    return decodeURIComponent(uri.slice('file://'.length)) !== file;
}

/** The line under the automatic change switch. */
export function autoLine(enabled, time, t) {
    return enabled ? t.autoAt.replace('{time}', time) : t.autoOff;
}

// Lock screen blur levels: [radius in px (before scaling), brightness]. GNOME's own is 90 / 0.65.
export const BLUR_LEVELS = {
    none: null,                 // no blur at all
    light: [18, 0.85],
    medium: [40, 0.75],
    strong: [90, 0.65],
};

/** [radius, brightness] to use, null for no blur; unknown values fall back to GNOME's. */
export function blurFor(level) {
    return level in BLUR_LEVELS ? BLUR_LEVELS[level] : BLUR_LEVELS.strong;
}
