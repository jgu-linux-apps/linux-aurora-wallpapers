// Tests for extension/lib/model.js. Run: gjs -m tests/extension/test_model.js
import System from 'system';
import * as M from '../../extension/lib/model.js';

let failed = 0;
function eq(actual, expected, what) {
    const a = JSON.stringify(actual), e = JSON.stringify(expected);
    if (a !== e) {
        failed++;
        print(`FAIL ${what}: ${a} != ${e}`);
    }
}
const t = M.STRINGS.pl;
const cur = {id: 'a1', title: 'Fjord', author: 'Jane', license: 'CC BY 4.0', source_url: 'https://x',
    thumbnail: '/t/a1.jpg'};

eq(M.pickLanguage(['pl_PL.UTF-8', 'pl', 'C']), 'pl', 'polish');
eq(M.pickLanguage(['en_US.UTF-8', 'C']), 'en', 'english');
eq(M.pickLanguage(['pl_PL.UTF-8', 'pl', 'C'], 'en'), 'en', 'setting wins over the system');
eq(M.pickLanguage(['en_US.UTF-8', 'C'], 'pl'), 'pl', 'setting wins: polish');
eq(M.pickLanguage(['pl_PL.UTF-8'], 'system'), 'pl', 'system follows the desktop');
eq(Object.keys(M.STRINGS.pl).sort().join(), Object.keys(M.STRINGS.en).sort().join(), 'same texts in both languages');

eq(M.parseState('not json'), null, 'broken json');
eq(M.parseState('{"version": 2}'), null, 'unknown version');
eq(M.parseState('{"version": 1, "x": 1}').x, 1, 'unknown keys are kept and ignored');

let v = M.describe(null, t);
eq([v.title, v.canPrevious, v.canNext, v.canChange, v.thumbnail], [t.none, false, false, true, null], 'no state');

v = M.describe({version: 1, current: cur, can_previous: true, busy: false, last_error: null}, t);
eq([v.title, v.subtitle, v.canPrevious, v.canNext, v.thumbnail, v.error],
    ['Fjord', 'Jane · CC BY 4.0', true, true, '/t/a1.jpg', null], 'current wallpaper');

v = M.describe({version: 1, current: cur, can_previous: true, busy: true}, t);
eq([v.subtitle, v.canPrevious, v.canNext, v.canChange], [t.busy, false, false, false], 'busy blocks buttons');

v = M.describe({version: 1, current: cur}, t, {pending: true});
eq([v.busy, v.canChange], [true, false], 'a sent command blocks until its answer');

v = M.describe({version: 1, current: cur, last_error: {code: 'offline', message: 'x'}}, t);
eq(v.error, 'Brak internetu', 'known error code is translated');
v = M.describe({version: 1, current: cur, last_error: {code: 'new-code', message: 'Raw'}}, t);
eq(v.error, 'Raw', 'unknown error code falls back to the message');
v = M.describe({version: 1, current: cur}, t, {callError: true});
eq(v.error, t.notRunning, 'failed D-Bus call');

eq(M.autoLine(true, '07:00', t), 'codziennie o 07:00', 'auto on');
eq(M.autoLine(false, '07:00', M.STRINGS.en), 'off', 'auto off');

eq(M.blurFor('none'), null, 'sharp');
eq(M.blurFor('medium'), [40, 0.75], 'medium');
eq(M.blurFor('bogus'), [90, 0.65], 'unknown level is GNOME default');

eq(M.isOutside('/a b/x.jpg', 'file:///a%20b/x.jpg'), false, 'same file, encoded uri');
eq(M.isOutside('/a/x.jpg', 'file:///usr/share/backgrounds/y.jpg'), true, 'other file');
v = M.describe({version: 1, current: {...cur, file: '/a/x.jpg'}}, t, {desktopUri: 'file:///b/y.jpg'});
eq(v.subtitle, t.outside, 'outside change is shown');

print(failed ? `${failed} FAILED` : 'OK');
if (failed)
    System.exit(1);
