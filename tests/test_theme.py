import copy
import os
import pickle
import tempfile
import unittest
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from unittest.mock import patch

from wcwidth import wcswidth

from hotdogdm._theme import Theme, render_bar, resolve_theme, strip_colors


@dataclass(frozen=True)
class BrandedTheme(Theme):
    brand: str = "generic"


@dataclass(frozen=True, slots=True)
class SlottedTheme(Theme):
    brand: str = "generic"


class ThemeTests(unittest.TestCase):
    def test_builtin_hotdog_stand_fits_a_wide_terminal(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "themes.toml"
        theme = resolve_theme("hotdog_stand")
        self.assertIs(Theme.load(path, name="hotdog_stand"), theme)
        self.assertIn("\x1b[1;38;2;", theme.filled)
        artwork = strip_colors(theme.filled).splitlines()
        width = max(map(wcswidth, artwork))
        self.assertEqual(theme.frame, "large")
        self.assertEqual((width, len(artwork)), (40, 24))
        self.assertEqual((theme._width, theme._height), (430, 24))
        blank = strip_colors(render_bar(0, 100, None, theme)).splitlines()
        self.assertTrue(any(row[6 : 6 + width].strip() for row in blank))
        for percent, filled in ((0, 0), (37, 3), (100, 10)):
            with self.subTest(percent=percent):
                frame = render_bar(percent, 100, theme._width, theme, height=24)
                self.assertIn("\x1b[97m", frame)
                rows = strip_colors(frame).splitlines()
                self.assertEqual(len(rows), 24)
                for i, row in enumerate(rows):
                    cap = i < 2 or i >= 22
                    left, right = ("######", "######") if cap else ("##    ", "    ##")
                    cells = "  ".join(
                        [artwork[i].ljust(width)] * filled
                        + [blank[i][6 : 6 + width]] * (10 - filled)
                    )
                    self.assertEqual(row, left + cells + right)
        self.assertEqual(render_bar(37, 100, 80, theme), "[###.......]")

    def test_config_can_override_builtin_hotdog_stand(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "themes.toml"
            path.write_text(
                '[hotdogdm]\ntheme = "hotdog_stand"\n'
                '[themes.hotdog_stand]\nfilled = "X"\nempty = "-"\n',
                encoding="utf-8",
            )
            self.assertEqual(resolve_theme(config=path), Theme("X", "-"))

    def test_large_frame_fits_by_visible_columns_and_rows(self):
        theme = Theme("界", ".", frame="large")
        frame = render_bar(37, 100, 33, theme, height=3)
        self.assertEqual(
            strip_colors(frame).splitlines(),
            [
                "##" + " " * 29 + "##",
                "# " + " ".join(["界"] * 3 + [". "] * 7) + " #",
                "##" + " " * 29 + "##",
            ],
        )
        self.assertTrue(
            all(wcswidth(row) == 33 for row in strip_colors(frame).splitlines())
        )
        self.assertEqual(render_bar(37, 100, 32, theme), "[###.......]")
        self.assertEqual(render_bar(37, 100, 33, theme, height=2), "[###.......]")
        self.assertEqual(
            render_bar(37, 100, 32, theme, ascii_only=True), "[###.......]"
        )
        self.assertEqual(render_bar(37, 100, 11, theme), "")

    def test_frame_spacing_and_marker_scale_with_cell_art(self):
        for w, h, gap, cap, stem, thickness, dot_w, dot_h in (
            (12, 6, 1, 2, 1, 1, 2, 1),
            (40, 24, 2, 6, 2, 2, 8, 4),
            (80, 48, 4, 12, 4, 4, 16, 8),
            (160, 6, 8, 2, 1, 1, 2, 1),
            (6, 96, 1, 2, 1, 1, 1, 1),
        ):
            with self.subTest(width=w, height=h):
                art = "\n".join(["界" * (w // 2)] * h)
                theme = Theme(art, frame="large")
                width = 2 * cap + 10 * w + 9 * gap
                full = strip_colors(
                    render_bar(100, 100, width, theme, height=h)
                ).splitlines()
                empty = strip_colors(
                    render_bar(0, 100, width, theme, height=h)
                ).splitlines()
                self.assertEqual((theme._width, theme._cell_height), (width, h))
                self.assertEqual(len(full), h)
                self.assertTrue(all(wcswidth(row) == width for row in full + empty))
                for i, row in enumerate(full):
                    ends = min(i, h - 1 - i) < thickness
                    left = "#" * cap if ends else ("#" * stem).ljust(cap)
                    right = "#" * cap if ends else ("#" * stem).rjust(cap)
                    self.assertEqual(
                        row, left + (" " * gap).join([art.splitlines()[i]] * 10) + right
                    )
                first_cell = [row[cap : cap + w] for row in empty]
                top = (h - dot_h) // 2
                self.assertTrue(
                    all(
                        not row.strip()
                        for row in first_cell[:top] + first_cell[top + dot_h :]
                    )
                )
                self.assertEqual(first_cell[top], ("#" * dot_w).center(w))
                self.assertEqual(first_cell[top + dot_h - 1], first_cell[top])
                if dot_h > 2:
                    self.assertIn(" ", first_cell[top + dot_h // 2].strip())
                self.assertEqual(render_bar(37, 100, width - 1, theme), "[###.......]")

    def test_custom_empty_art_is_centered_and_preserves_colors_and_wide_characters(
        self,
    ):
        theme = Theme(
            "FFFF\nFFFF\nFFFF\nFFFF", "\x1b[31m界", frame="large", left="|", right="|"
        )
        rows = render_bar(0, 100, None, theme).splitlines()
        self.assertIn(" \x1b[31m界\x1b[0m ", rows[1])
        strip = [strip_colors(row)[1:-1] for row in rows]
        self.assertEqual(strip, [" " * 49, " ".join([" 界 "] * 10), " " * 49, " " * 49])

    def test_toml_large_frame_can_omit_the_empty_cell(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "themes.toml"
            path.write_text(
                '[themes.dots]\nframe="large"\nfilled="xxx"', encoding="utf-8"
            )
            self.assertEqual(Theme.load(path, name="dots"), Theme("xxx", frame="large"))

    def test_explicit_default_symbol_is_literal_in_large_frames(self):
        art = "F" * 40 + "\n" + "F" * 40
        automatic = Theme(art, frame="large")
        literal = Theme(art, "▫️", frame="large")
        self.assertEqual(Theme(), Theme("🌭", "▫️"))
        self.assertNotEqual(automatic, literal)
        self.assertEqual(replace(Theme(art), frame="large"), automatic)
        self.assertEqual(replace(automatic, empty="▫️"), literal)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "themes.toml"
            path.write_text(
                '[themes.art]\nframe="large"\nfilled="FF"\nempty="▫️"', encoding="utf-8"
            )
            from_toml = Theme.load(path, name="art")
        for theme, symbols in ((automatic, 0), (literal, 10), (from_toml, 10)):
            for copy_ in (
                replace(theme),
                copy.deepcopy(theme),
                pickle.loads(pickle.dumps(theme)),
            ):
                self.assertEqual(theme, copy_)
                self.assertEqual(render_bar(0, 100, None, copy_).count("▫️"), symbols)

    def test_worker_round_trip_preserves_subclass_state(self):
        for cls in (BrandedTheme, SlottedTheme):
            theme = cls("x", frame="large", glyphs={"W": "ww"}, brand="example")
            for restored in (copy.deepcopy(theme), pickle.loads(pickle.dumps(theme))):
                self.assertIs(type(restored), cls)
                self.assertEqual(restored, theme)
                self.assertEqual(restored.brand, "example")
                self.assertEqual(
                    render_bar(0, 100, None, restored), render_bar(0, 100, None, theme)
                )
                with self.assertRaises(TypeError):
                    restored.glyphs["A"] = "a"

    def test_toml_custom_borders_and_unicode_glyphs(self):
        config = r"""
[themes.custom]
filled = "x"
empty = "."
frame = "large"
left = "界\n|\n界"
right = ">"
[themes.custom.glyphs]
"Ω" = "\u001b[32mx\nxx"
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "themes.toml"
            path.write_text(config, encoding="utf-8")
            theme = Theme.load(path, name="custom")
        self.assertEqual((theme._width, theme._height), (22, 3))
        self.assertEqual(
            render_bar(10, 100, 22, theme, height=3).splitlines(),
            [
                "界" + " " * 19 + ">",
                "| " + " ".join(["x"] + ["."] * 9) + ">",
                "界" + " " * 19 + ">",
            ],
        )
        self.assertEqual(theme.glyphs["Ω"], "\x1b[32mx\nxx")
        self.assertEqual(
            theme._glyph_rows["Ω"], ("\x1b[32mx\x1b[0m ", "\x1b[32mxx\x1b[0m")
        )

    def test_tall_custom_border_centers_shorter_side_and_original_cells(self):
        height = 45
        theme = Theme(
            "x", ".", frame="large", left="\n".join(["|"] * height), right="a\nb\nc"
        )
        rows = render_bar(100, 100, 21, theme, height=height).splitlines()
        self.assertEqual(len(rows), height)
        self.assertEqual(rows[0], "|" + " " * 20)
        self.assertEqual(rows[height // 2 - 1], "|" + " " * 19 + "a")
        self.assertEqual(rows[height // 2], "|" + " ".join("x" * 10) + "b")
        self.assertEqual(rows[height // 2 + 1], "|" + " " * 19 + "c")

    def test_glyphs_are_immutable_and_themes_round_trip_between_workers(self):
        source = {"Å": "AA\n A"}
        custom = Theme("+", ".", frame="large", left="<", right=">", glyphs=source)
        source["Å"] = "changed"
        self.assertEqual(custom.glyphs["Å"], "AA\n A")
        with self.assertRaises(TypeError):
            custom.glyphs["X"] = "x"
        for theme in (Theme(), custom):
            exported = asdict(theme)
            self.assertIsInstance(exported["glyphs"], dict)
            self.assertIsInstance(exported["_glyph_rows"], dict)
            exported["glyphs"]["X"] = "new"
            self.assertNotIn("X", theme.glyphs)
            for restored in (pickle.loads(pickle.dumps(theme)), copy.deepcopy(theme)):
                self.assertEqual(restored, theme)
                self.assertEqual(hash(restored), hash(theme))
                self.assertEqual(restored._glyph_rows, theme._glyph_rows)
                self.assertEqual(
                    render_bar(37, 100, None, restored),
                    render_bar(37, 100, None, theme),
                )

    def test_unpickles_legacy_theme_from_its_original_cells(self):
        class LegacyTheme:
            def __reduce__(self):
                # v0.2.0 returned this instance state, including its cached pairs.
                state = {
                    "filled": "+",
                    "empty": "-",
                    "_rows": (("+", "-"),),
                    "_width": 12,
                }
                return object.__new__, (Theme,), state

        theme = pickle.loads(pickle.dumps(LegacyTheme()))
        self.assertEqual(theme, Theme("+", "-"))
        self.assertEqual(render_bar(37, 100, 12, theme), "[+++-------]")

    def test_large_theme_options_validate_art_and_remain_keyword_only(self):
        with self.assertRaises(TypeError):
            Theme("x", ".", "large")
        for options in (
            {"frame": "other"},
            {"frame": True},
            {"frame": "large", "left": ""},
            {"frame": "large", "right": "\x1b[2J"},
            {"left": "l"},
            {"glyphs": []},
            {"glyphs": {"ab": "x"}},
            {"glyphs": {"\n": "x"}},
            {"glyphs": {"\u0301": "x"}},
            {"glyphs": {"x": ""}},
            {"glyphs": {"x": "\x1b[2J"}},
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                Theme(**options)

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
                '[themes.hotdog]\nfilled = "x"\nempty = "."\nunknown = "x"',
                '[themes.hotdog]\nfilled = "x"\nempty = "."\nglyphs = []',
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
