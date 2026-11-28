import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from wcwidth import wcswidth

from hotdogdm._theme import Theme, render_bar, resolve_theme, strip_colors


class ThemeTests(unittest.TestCase):
    def test_hotdog_stand_example_fits_a_wide_terminal(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "themes.toml"
        theme = Theme.load(path, name="hotdog_stand")
        artwork = strip_colors(theme.filled).splitlines()
        width = max(map(len, artwork))
        self.assertGreater(len(artwork), 1)
        for percent, filled in ((37, 3), (100, 10)):
            with self.subTest(percent=percent):
                frame = render_bar(percent, 100, 402, theme, height=24)
                self.assertIn("\x1b[", frame)
                expected = [
                    "[" + row.ljust(width) * filled + " " * width * (10 - filled) + "]"
                    for row in artwork
                ]
                self.assertEqual(strip_colors(frame).splitlines(), expected)
        self.assertEqual(render_bar(37, 100, 80, theme), "[###.......]")

    def test_hotdogs_represent_full_tenths(self):
        expected = "[" + "🌭" * 3 + "▫️" * 7 + "]"
        self.assertEqual(render_bar(37, 100, 22, Theme()), expected)
        self.assertEqual(render_bar(99, 100, 22, Theme()).count("🌭"), 9)
        self.assertEqual(render_bar(100, 100, 22, Theme()).count("🌭"), 10)

    def test_config_selects_named_art_and_preserves_layout(self):
        config = """
[hotdogdm]
theme = "cup"
[themes.cup]
filled = '''
 __
|##|
 --\x20
'''
empty = '''
 __
|  |
 --\x20
'''
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "themes.toml"
            path.write_text(config, encoding="utf-8")
            theme = Theme.load(path)
            self.assertEqual(Theme.load(path, name="beer").filled, "🍺")
        rows = render_bar(37, 100, 42, theme).splitlines()
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1], "[" + "|##|" * 3 + "|  |" * 7 + "]")
        self.assertEqual(rows[2], "[" + " -- " * 10 + "]")
        self.assertTrue(all(wcswidth(row) == 42 for row in rows))
        self.assertEqual(render_bar(37, 100, 41, theme), "[###.......]")
        self.assertEqual(render_bar(37, 100, 11, theme), "")

    def test_env_path_explicit_selection_and_direct_theme(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "beer.toml"
            first.write_text('[hotdogdm]\ntheme="beer"', encoding="utf-8")
            second = Path(tmp) / "custom.toml"
            second.write_text(
                '[themes.hotdog]\nfilled="+"\nempty=" "', encoding="utf-8"
            )
            with patch.dict(os.environ, {"HOTDOGDM_CONFIG": str(first)}):
                self.assertEqual(resolve_theme().filled, "🍺")
                self.assertEqual(resolve_theme(config=second).filled, "+")
                self.assertEqual(resolve_theme(theme="ascii").filled, "#")
                direct = Theme("😀", " ")
                self.assertIs(resolve_theme(direct, Path(tmp) / "absent"), direct)

    def test_unicode_width_and_asymmetric_cell_height(self):
        theme = Theme("👩‍💻\ne\u0301", "界")
        rows = render_bar(4, 10, 22, theme).splitlines()
        self.assertEqual(rows[0], "[" + "👩‍💻" * 4 + "界" * 6 + "]")
        self.assertEqual(rows[1], "[" + "e\u0301 " * 4 + "  " * 6 + "]")
        self.assertEqual(render_bar(4, 10, 80, theme, ascii_only=True), "[####......]")

    def test_invalid_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.toml"
            for contents in (
                '[hotdogdm]\ntheme = "missing"',
                "[hotdogdm]\ntheme = 1",
                "themes = 5",
                '[themes.hotdog]\nfilled = "x"',
                '[themes.hotdog]\nfilled = true\nempty = " "',
            ):
                with self.subTest(contents=contents):
                    path.write_text(contents, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        Theme.load(path)

    def test_invalid_cell_text(self):
        for invalid in ("", "\x00", "\x1b[1A", "a\rb", "\t", "\u0301"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                Theme(filled=invalid)

    def test_intensity_carries_across_rows_and_resets_independently_of_color(self):
        theme = Theme(filled="\x1b[1;33mA\nB\x1b[22m\nC", empty=".\n.\n.")
        first, second, third = render_bar(1, 10, 12, theme).splitlines()
        self.assertIn("\x1b[1;33mA\x1b[0m.", first)
        prefix, rest = second.split("B")
        self.assertIn("\x1b[1m", prefix)
        self.assertIn("\x1b[33m", prefix)
        self.assertTrue(rest.startswith("\x1b[22m\x1b[0m."))
        self.assertEqual(third, "[\x1b[33mC\x1b[0m" + "." * 9 + "]")

    def test_color_fields_only_accept_complete_sgr_color_sequences(self):
        for sequence in (
            "\x1b]0;title\x07",  # Window title
            "\x9b2J",  # C1 form of CSI
            "\x1b[2J",  # Erase display
            "\x1b[5m",  # Blinking text
            "\x1b[38;5;256m",
            "\x1b[48;2;0;255m",
            "\x1b[38;2;0;-1;255m",
            "\x1b[31",
            "\x1b[31\nm",
        ):
            with self.subTest(sequence=sequence), self.assertRaises(ValueError):
                Theme(empty=sequence + ".")
