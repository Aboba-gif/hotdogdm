import io
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from wcwidth import wcswidth

from hotdogdm import Theme, hddm

SGR = re.compile(r"\x1b\[[0-9;]*m")


class TerminalArtTests(unittest.TestCase):
    def test_tall_toml_art_redraws_at_the_exact_terminal_bounds(self):
        height = 8
        filled = [f"|{i:02}:########|" for i in range(height)]
        empty = [f"|{i:02}:        |" for i in range(height)]
        config = (
            '[hotdogdm]\ntheme = "tiles"\n[themes.tiles]\n'
            + 'filled = """\n\\u001b[32m'
            + "\n".join(filled)
            + '\n"""\n'
            + "empty = '''\n"
            + "\n".join(empty)
            + "\n'''\n"
        )
        # Leave the terminal's final column free so the cursor does not wrap.
        columns = wcswidth("Tiles [] 30%") + 10 * wcswidth(filled[0]) + 1
        stream = io.StringIO()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"NO_COLOR": "", "TERM": "xterm-256color"}),
            patch.object(stream, "isatty", return_value=True),
            patch("hotdogdm._progress._terminal_size") as terminal_size,
            patch("hotdogdm._progress._cursor_motion_available", return_value=True),
        ):
            path = Path(tmp) / "tiles.toml"
            path.write_text(config, encoding="utf-8")
            terminal_size.return_value = os.terminal_size((columns, height))
            with hddm(
                total=100,
                desc="Tiles",
                config=path,
                stream=stream,
                mode="terminal",
                mininterval=0,
            ) as bar:
                start = stream.tell()
                bar.update(30)
                redraw = stream.getvalue()[start:]
                self.assertEqual(redraw.count("\x1b[1A"), height - 1)
                self.assertIn("\x1b[32m", redraw)
                frame = redraw[redraw.index("Tiles ") :]
                rows = SGR.sub("", frame).splitlines()
                expected = [
                    "[" + full * 3 + blank * 7 + "]"
                    for full, blank in zip(filled, empty, strict=True)
                ]
                expected[0] = f"Tiles {expected[0]} 30%"
                self.assertEqual(
                    rows, expected[:1] + ["      " + s for s in expected[1:]]
                )
                self.assertTrue(all(wcswidth(row) < columns for row in rows))

                # One missing column collapses all eight rows into one ASCII bar.
                terminal_size.return_value = os.terminal_size((columns - 1, height))
                start = stream.tell()
                bar.update(0)
                compact = stream.getvalue()[start:]
                self.assertEqual(compact.count("\x1b[2K"), height)
                self.assertTrue(compact.endswith("Tiles [###.......] 30%"))
                self.assertIsNone(SGR.search(compact))

                terminal_size.return_value = os.terminal_size((columns, height - 1))
                start = stream.tell()
                bar.update(10)
                self.assertTrue(
                    stream.getvalue()[start:].endswith("Tiles [####......] 40%")
                )

                terminal_size.return_value = os.terminal_size((columns, height))
                start = stream.tell()
                bar.update(0)
                restored = SGR.sub("", stream.getvalue()[start:])
                self.assertIn(filled[-1] * 4 + empty[-1] * 6, restored)

                # On resize the previous art can wrap onto several physical rows.
                rows = restored[restored.index("Tiles ") :].splitlines()
                wrapped_rows = sum((wcswidth(row) + 3) // 4 for row in rows)
                terminal_size.return_value = os.terminal_size((4, wrapped_rows))
                start = stream.tell()
                bar.update(0)
                narrow = stream.getvalue()[start:]
                self.assertEqual(narrow.count("\x1b[2K"), wrapped_rows)
                self.assertTrue(narrow.endswith("40%"))

                terminal_size.return_value = os.terminal_size((3, 8))
                start = stream.tell()
                bar.update(0)
                self.assertTrue(stream.getvalue()[start:].endswith("."))

    def test_foreground_and_background_colors_do_not_change_cell_width(self):
        for parameters, reset in (
            ("31", "39"),
            ("104", "49"),
            ("38;5;214", "39"),
            ("48;5;0", "49"),
            ("38;2;0;127;255", "39"),
            ("48;2;255;0;1", "49"),
        ):
            with self.subTest(parameters=parameters):
                color = f"\x1b[{parameters}m"
                theme = Theme(filled=color + "界\n空", empty="~~\n~~")
                stream = io.StringIO()
                with (
                    patch.dict(os.environ, {"NO_COLOR": "", "TERM": "xterm-256color"}),
                    patch.object(stream, "isatty", return_value=True),
                    patch(
                        "hotdogdm._progress._cursor_motion_available", return_value=True
                    ),
                    patch(
                        "hotdogdm._progress._terminal_size",
                        return_value=os.terminal_size((27, 2)),
                    ),
                    hddm(total=10, theme=theme, stream=stream, mininterval=0) as bar,
                ):
                    start = stream.tell()
                    bar.update(3)
                    redraw = stream.getvalue()[start:]
                    frame = redraw[redraw.index("[" + color) :]
                    rows = frame.splitlines()
                    self.assertEqual(len(rows), 2)
                    for i, glyph in enumerate(("界", "空")):
                        row = rows[i]
                        plain = "[" + glyph * 3 + "~~" * 7 + "]"
                        self.assertEqual(
                            SGR.sub("", row), plain + (" 30%" if i == 0 else "")
                        )
                        self.assertIn(color, row[: row.index(glyph)])
                        transition = row[row.rindex(glyph) + 1 : row.index("~")]
                        self.assertRegex(transition, rf"\x1b\[(?:0|{reset})?m")

    def test_terminal_color_opt_out_and_legacy_output(self):
        theme = Theme(filled="\x1b[32m+", empty="-")
        for no_color, cursor_motion in (("1", True), ("", False)):
            with self.subTest(no_color=no_color, cursor_motion=cursor_motion):
                stream = io.StringIO()
                with (
                    patch.dict(os.environ, {"NO_COLOR": no_color, "TERM": "xterm"}),
                    patch.object(stream, "isatty", return_value=True),
                    patch(
                        "hotdogdm._progress._cursor_motion_available",
                        return_value=cursor_motion,
                    ),
                    patch(
                        "hotdogdm._progress._terminal_size",
                        return_value=os.terminal_size((80, 24)),
                    ),
                    hddm(total=10, theme=theme, stream=stream) as bar,
                ):
                    bar.update(3)
                output = stream.getvalue()
                self.assertIn("[+++-------] 30%", output)
                self.assertIsNone(SGR.search(output))
