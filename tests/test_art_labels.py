import io
import os
import unittest
from unittest.mock import patch

from wcwidth import wcswidth

from hotdogdm import Theme, hddm
from hotdogdm._letters import _ALPHABET, large_header
from hotdogdm._theme import strip_colors


class ArtLabelTests(unittest.TestCase):
    def test_overlong_ascii_label_is_validated_once_and_omitted_on_refresh(self):
        class Label(str):
            scans = 0

            def __iter__(self):
                self.scans += 1
                return super().__iter__()

        desc = Label("A" * 100_000)
        theme = Theme(filled="abc\nabc", frame="large", glyphs={"A": "."})
        stream = io.StringIO()
        with (
            patch("hotdogdm._progress._terminal_size") as size,
            patch("hotdogdm._progress._cursor_motion_available", return_value=True),
        ):
            size.return_value = os.terminal_size((431, 31))
            with hddm(
                total=100,
                desc=desc,
                theme=theme,
                mode="terminal",
                stream=stream,
                mininterval=0,
            ) as bar:
                bar.update(37)
                output = strip_colors(stream.getvalue())
                self.assertIn("abc abc abc", output)
                self.assertIn("37%", output)
                self.assertNotIn("AAAA", output)
                size.return_value = os.terminal_size((20, 2))
                bar.update(63)
        self.assertTrue(stream.getvalue().endswith("[##########] 100%\n"))
        self.assertEqual(desc.scans, 1)

    def test_printable_ascii_including_punctuation_uses_the_art_font(self):
        self.assertEqual(set(_ALPHABET), {chr(code) for code in range(32, 127)})
        for glyph in _ALPHABET.values():
            self.assertEqual(len(glyph), 7)
            self.assertEqual(len({len(row) for row in glyph}), 1)
        header = large_header("T @", "37%", {"T": ("TT", "TT")}, 100, 100, 7)
        self.assertTrue(header[-2].startswith("TT"))
        self.assertNotIn("@", "".join(header))

    def test_custom_glyph_resets_do_not_change_the_next_builtin_glyph(self):
        for start, reset in [("31", ""), ("31", "39"), ("1", "22")]:
            with self.subTest(reset=reset):
                theme = Theme(glyphs={"A": f"\x1b[{start}mX\x1b[{reset}m"})
                header = large_header(
                    "AT", "0%", theme._glyph_rows, 70, 70, 7, color=True
                )
                tail = header[-1].split("X", 1)[1]
                before_next_ink = tail.split("#", 1)[0].rstrip()
                self.assertTrue(before_next_ink.endswith("\x1b[1;97m"))

    def test_unicode_description_can_have_ascii_ink_on_an_ascii_stream(self):
        theme = Theme(filled="#", empty=".", frame="large", glyphs={"Ω": "AAAA\nBBBB"})
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="ascii")
        with (
            patch(
                "hotdogdm._progress._terminal_size",
                return_value=os.terminal_size((160, 20)),
            ),
            patch("hotdogdm._progress._cursor_motion_available", return_value=True),
            hddm(total=3, desc="Ω", theme=theme, mode="terminal", stream=stream),
        ):
            self.assertIn(b"AAAA", raw.getvalue())
            self.assertIn(b"BBBB", raw.getvalue())

    def test_training_and_exact_percentage_use_separate_seven_row_letters(self):
        header = large_header("Training", "37%", {}, 160, 160, 7)
        self.assertIsNotNone(header)
        self.assertEqual(len(header), 7)
        self.assertTrue(all(len(row) == 160 for row in header))
        # The T has a solid cap, followed by a lowercase r with a shoulder.
        self.assertTrue(header[0].startswith("########## " + " " * 8))
        self.assertTrue(header[2].startswith("    ##     ##  ####"))
        # Check the 3 and the width of the 7 and percent sign in terminal columns.
        right = [row[-34:] for row in header]
        self.assertEqual(
            [row[:10] for row in right],
            [
                "########  ",
                "        ##",
                "        ##",
                "  ######  ",
                "        ##",
                "        ##",
                "########  ",
            ],
        )
        self.assertTrue(right[0][11:].startswith("########## "))
        self.assertTrue(right[-1].endswith("##      ##  "))

    def test_user_glyphs_preserve_width_color_and_baseline(self):
        glyphs = {"Ω": (" /\\ ", "/__\\"), "3": ("三",), "%": ("!!",)}
        header = large_header("Ω", "3%", glyphs, 12, 12, 2)
        self.assertEqual(header, (" /\\         ", "/__\\   三 !!"))
        self.assertTrue(all(wcswidth(row) == 12 for row in header))
        self.assertEqual(large_header("Ω", "3%", glyphs, 12, 12, 1), ("Ω         3%",))
        colored = {"Ω": ("\x1b[31mX\x1b[0m",)}
        header = large_header("Ω", "%", colored, 20, 20, 7)
        self.assertIn("\x1b[31mX\x1b[0m", header[-1])
        self.assertEqual(wcswidth(strip_colors(header[-1])), 20)

    def test_unknown_graphemes_survive_as_literal_text(self):
        label = "包👩🏽‍🔬"
        header = large_header(label, "37%", {}, 65, 65, 7)
        self.assertTrue(header[-1].startswith(label))
        self.assertTrue(all(wcswidth(row) == 65 for row in header))

    def test_lettering_scales_in_two_axes_with_the_cell_height(self):
        native = large_header("T", "37%", {}, 65, 65, 7)
        for cell_height, scale in ((24, 1), (48, 2), (96, 4)):
            with self.subTest(cell_height=cell_height):
                result = large_header(
                    "T",
                    "37%",
                    {},
                    65 * scale,
                    65 * scale,
                    7 * scale,
                    cell_height=cell_height,
                )
                expected = tuple(
                    "".join(char * scale for char in row)
                    for row in native
                    for _ in range(scale)
                )
                self.assertEqual(result, expected)

    def test_smaller_lettering_keeps_art_visible(self):
        for height in (1, 3, 6, 7, 9):
            with self.subTest(height=height):
                small = large_header(
                    "Training", "37%", {}, 22, 22, 7, cell_height=height
                )
                self.assertEqual(small, ("Training" + " " * 11 + "37%",))
        for height in (10, 15, 17):
            with self.subTest(height=height):
                medium = large_header(
                    "Training", "37%", {}, 160, 160, 7, cell_height=height
                )
                self.assertEqual(len(medium), 5)
                self.assertEqual(
                    [row[-24:-18] for row in medium],
                    ["######", "    ##", "  ####", "    ##", "######"],
                )
        self.assertEqual(
            len(large_header("T", "37%", {}, 160, 160, 6, cell_height=24)), 5
        )
        # Space for one standard font but not its 2x version.
        baseline = large_header("T", "37%", {}, 65, 65, 7)
        self.assertEqual(
            large_header("T", "37%", {}, 65, 65, 14, cell_height=48), baseline
        )
        self.assertEqual(
            len(large_header("T", "37%", {}, 140, 140, 13, cell_height=48)), 7
        )
        self.assertTrue(
            large_header("T", "37%", {}, 65, 65, 1, cell_height=96)[0].endswith("37%")
        )
        self.assertIsNone(large_header("T", "37%", {}, 65, 64, 14, cell_height=48))

    def test_ansi_unicode_glyphs_double_by_grapheme(self):
        text = "e\u0301界👩‍🔬"
        custom = {"X": ("\x1b[31m" + text + "\x1b[0m",) * 7}
        result = large_header(
            "X", "37%", custom, 160, 160, 14, cell_height=48, color=True
        )
        expected = "\x1b[31me\u0301e\u0301界界👩‍🔬👩‍🔬\x1b[0m"
        self.assertEqual(len(result), 14)
        self.assertTrue(all(expected in row for row in result))
        self.assertTrue(all(wcswidth(strip_colors(row)) == 160 for row in result))
        inside_cluster = {"X": ("e\x1b[31m\u0301\x1b[0m",) * 7}
        unchanged = large_header(
            "X", "37%", inside_cluster, 160, 160, 14, cell_height=48
        )
        self.assertFalse(any(row.startswith("e") for row in unchanged[:7]))
        self.assertTrue(
            all(row.startswith(inside_cluster["X"][0]) for row in unchanged[7:])
        )

    def test_already_tall_custom_glyphs_keep_their_natural_height(self):
        custom = {"X": ("abc",) * 11}
        result = large_header("X", "37%", custom, 160, 160, 14, cell_height=48)
        self.assertTrue(all(row.startswith("abc ") for row in result[-11:]))
        self.assertFalse(any(row.startswith("abc") for row in result[:-11]))

    def test_full_header_redraws_and_collapses_on_resize(self):
        theme = Theme(filled="\n".join(["foo"] * 10), empty=" . ", frame="large")
        stream = io.StringIO()
        with (
            patch("hotdogdm._progress._terminal_size") as size,
            patch("hotdogdm._progress._cursor_motion_available", return_value=True),
        ):
            size.return_value = os.terminal_size((180, 15))
            with hddm(
                total=100,
                desc="Training",
                stream=stream,
                mode="terminal",
                theme=theme,
                mininterval=0,
            ) as bar:
                begin = stream.tell()
                bar.update(37)
                self.assertEqual(stream.getvalue()[begin:].count("\x1b[2K"), 15)
                size.return_value = os.terminal_size((180, 14))
                begin = stream.tell()
                bar.update(0)
                intermediate = strip_colors(stream.getvalue()[begin:])
                self.assertIn("Training", intermediate)
                self.assertIn("37%", intermediate)
                self.assertIn("foo", intermediate)
                size.return_value = os.terminal_size((180, 10))
                begin = stream.tell()
                bar.update(0)
                redraw = stream.getvalue()[begin:]
                self.assertEqual(redraw.count("\x1b[2K"), 10)
                self.assertTrue(redraw.endswith("Training [###.......] 37%"))

    def test_without_color_preserves_art_glyphs_and_plain_logs(self):
        theme = Theme(
            filled="xx", empty="..", frame="large", glyphs={"Å": "\x1b[31mzz\x1b[0m"}
        )
        stream = io.StringIO()
        with (
            patch.dict(os.environ, {"NO_COLOR": "1"}),
            patch(
                "hotdogdm._progress._terminal_size",
                return_value=os.terminal_size((100, 20)),
            ),
            patch("hotdogdm._progress._cursor_motion_available", return_value=True),
            hddm(total=100, desc="Å", theme=theme, stream=stream, mode="terminal"),
        ):
            self.assertIn("zz", stream.getvalue())
            self.assertNotIn("\x1b[31m", stream.getvalue())
            self.assertNotIn("\x1b[1;97m", stream.getvalue())
        log = io.StringIO()
        with hddm(total=100, desc="Å", theme=theme, stream=log, mode="log") as bar:
            bar.update(37)
        self.assertEqual(log.getvalue().splitlines()[-1], "Å 37%")
