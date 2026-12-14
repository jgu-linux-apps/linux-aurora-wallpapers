"""Every text the app shows exists in both languages, and the language setting works."""
import ast
import os
import re
import string
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401  (sets sys.path)

from aurora_wallpapers import i18n, prefs

APP = Path(__file__).resolve().parents[2] / "app" / "aurora_wallpapers"


def shown_texts():
    """Literal strings passed to _() anywhere in the app, with where they are."""
    found = {}
    for path in sorted(APP.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(), str(path))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_"
                    and node.args and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                found.setdefault(node.args[0].value, f"{path.name}:{node.lineno}")
    return found


def fields(text):
    return sorted(f for _lit, f, _spec, _conv in string.Formatter().parse(text) if f)


class TranslationTest(unittest.TestCase):
    def test_every_text_has_polish(self):
        missing = {t: where for t, where in shown_texts().items() if t not in i18n.PL}
        self.assertEqual(missing, {}, "texts without a Polish translation")

    def test_choice_labels_have_polish(self):
        # labels kept in tables and translated where they are shown
        for table in (prefs.STYLES, prefs.BLURS, prefs.LIMITS):
            for _key, label in table:
                if not re.fullmatch(r"[\d ]+[MG]B", label):   # sizes read the same in both
                    self.assertIn(label, i18n.PL, label)

    def test_placeholders_match(self):
        for en, pl in i18n.PL.items():
            self.assertEqual(fields(en), fields(pl), en)

    def test_no_unused_translations(self):
        used = set(shown_texts())
        used |= {label for table in (prefs.STYLES, prefs.BLURS, prefs.LIMITS) for _k, label in table}
        source = "\n".join(p.read_text() for p in APP.rglob("*.py") if p.name != "i18n.py")
        # a text may also be built in a table elsewhere: count any literal occurrence in the code
        unused = [t for t in i18n.PL if t not in used and repr(t) not in source and f'"{t}"' not in source]
        self.assertEqual(unused, [], "Polish texts no longer used by the app")

    def test_polish_differs_from_english(self):
        # a copied English text in PL usually means a forgotten translation
        same = [en for en, pl in i18n.PL.items()
                if en == pl and re.search(r"[a-z]{4}", en) and en not in KEEP_AS_IS]
        self.assertEqual(same, [])


KEEP_AS_IS = {"Aurora", "Bing", "NASA", "Wikimedia", "Wikimedia Commons", "Aurora Wallpapers"}


class LanguageSettingTest(unittest.TestCase):
    def tearDown(self):
        i18n.set_language("system")

    def _with_env(self, **env):
        clean = {k: v for k, v in os.environ.items() if k != "AURORA_WALLPAPERS_LANG"}
        clean.update(env)
        return mock.patch.dict(os.environ, clean, clear=True)

    def test_setting_chooses_the_language(self):
        with self._with_env():
            i18n.set_language("en")
            self.assertEqual(i18n.lang(), "en")
            self.assertEqual(i18n._("Preferences"), "Preferences")
            i18n.set_language("pl")
            self.assertEqual(i18n.lang(), "pl")
            self.assertEqual(i18n._("Preferences"), i18n.PL["Preferences"])

    def test_system_follows_the_desktop(self):
        with self._with_env(), mock.patch.object(i18n, "_SYSTEM", "pl"):
            i18n.set_language("system")
            self.assertEqual(i18n.lang(), "pl")

    def test_environment_wins_for_tests(self):
        with self._with_env(AURORA_WALLPAPERS_LANG="en"):
            i18n.set_language("pl")
            self.assertEqual(i18n.lang(), "en")


if __name__ == "__main__":
    unittest.main()
