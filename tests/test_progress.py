import io
import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from hotdogdm import Theme, hddm


class Terminal(io.StringIO):
    def isatty(self):
        return True


class ProgressTests(unittest.TestCase):
    def test_manual_exact_percentage_and_ten_cells(self):
        stream = Terminal()
        with hddm(
            total=100, desc="Training", mode="terminal", stream=stream
        ) as progress:
            progress.update(37)
        expected = "Training [" + "🌭" * 3 + "▫️" * 7 + "] 37%"
        self.assertIn(expected, stream.getvalue())
        self.assertTrue(stream.getvalue().endswith("\n"))
        self.assertEqual(progress.completed, 37)

    def test_iteration_over_sized_and_unsized_inputs(self):
        for items, expected in [(range(3), "train 100%"), (iter([1, 2, 3]), "train 3")]:
            with self.subTest(items=items):
                stream = io.StringIO()
                self.assertEqual(len(list(hddm(items, desc="train", stream=stream))), 3)
                self.assertEqual(stream.getvalue().splitlines()[-1], expected)

    def test_empty_work_and_early_exit(self):
        stream = io.StringIO()
        self.assertEqual(list(hddm([], stream=stream)), [])
        self.assertEqual(stream.getvalue(), "0/0\n")
        with hddm(range(4), stream=stream) as progress:
            for i in progress:
                if i == 1:
                    break
        self.assertEqual(progress.completed, 1)
        self.assertEqual(stream.getvalue().splitlines()[-1], "25%")

    def test_exception_in_context_is_visible(self):
        stream = io.StringIO()
        with self.assertRaises(ArithmeticError):
            with hddm(range(3), stream=stream) as progress:
                for i in progress:
                    if i == 1:
                        raise ArithmeticError
        self.assertEqual(stream.getvalue().splitlines()[-1], "33% failed")

    def test_exception_from_iterator_is_visible(self):
        def source():
            yield 1
            raise ValueError("read error")

        stream = io.StringIO()
        with self.assertRaisesRegex(ValueError, "read error"):
            list(hddm(source(), total=4, stream=stream))
        self.assertEqual(stream.getvalue().splitlines()[-1], "25% failed")

    def test_a_broken_output_preserves_the_application_error(self):
        class DisconnectedStream(io.StringIO):
            def write(self, text):
                if "failed" in text:
                    raise BrokenPipeError("reader disconnected")
                return super().write(text)

        def source(error):
            yield 1
            raise error

        for use_iterator in (False, True):
            error = ArithmeticError("computation failed")
            stream = DisconnectedStream()
            with self.subTest(use_iterator=use_iterator):
                with self.assertRaises(ArithmeticError) as raised:
                    if use_iterator:
                        list(hddm(source(error), total=4, stream=stream))
                    else:
                        with hddm(total=4, stream=stream):
                            raise error
                self.assertIs(raised.exception, error)
                self.assertIn("reader disconnected", error.__notes__[0])

    def test_overlong_iterable_withholds_excess_items(self):
        for total in (0, 1):
            with self.subTest(total=total):
                visited = []
                with self.assertRaisesRegex(ValueError, "more units than total"):
                    for item in hddm([1, 2], total=total, mode="off"):
                        visited.append(item)
                self.assertEqual(visited, [1, 2][:total])

    def test_off_and_missing_standard_error_allow_counting_without_a_theme(self):
        with patch.dict(os.environ, {"HOTDOGDM_CONFIG": "unused-missing-theme.toml"}):
            self.assertEqual(list(hddm(range(3), mode="off")), [0, 1, 2])
            with (
                patch("sys.stderr", None),
                patch("hotdogdm._progress._in_notebook", return_value=False),
            ):
                with hddm(total=4) as bar:
                    bar.update(3)
                self.assertEqual(bar.completed, 3)
                with self.assertRaisesRegex(ValueError, "requires a stream"):
                    hddm(mode="log")

    def test_explicit_notebook_mode_requires_a_kernel(self):
        with patch("hotdogdm._progress._in_notebook", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "active IPython kernel"):
                hddm(mode="notebook")

    def test_timing_and_log_output_do_not_duplicate_frames(self):
        stream = io.StringIO()
        with patch("hotdogdm._progress.monotonic", return_value=2.0) as clock:
            bar = hddm(total=1000, stream=stream, mininterval=3)
            bar.update(20)
            self.assertEqual(stream.getvalue(), "0%\n")
            clock.return_value = 6.0
            bar.update(17)
            bar.close()
            bar.close()
        self.assertEqual(stream.getvalue(), "0%\n3%\n")

    def test_manual_count_validation_is_atomic(self):
        bar = hddm(total=4, mode="off")
        bar.update(2)
        for value, exc in [
            (True, TypeError),
            (-1, ValueError),
            (2.0, TypeError),
            (3, ValueError),
        ]:
            with self.subTest(value=value), self.assertRaises(exc):
                bar.update(value)
        self.assertEqual(bar.completed, 2)
        bar.close()
        with self.assertRaises(RuntimeError):
            bar.update()

    def test_options_are_checked(self):
        for kwargs in [
            {"total": -1},
            {"desc": "a\nb"},
            {"mode": "unknown"},
            {"mininterval": float("nan")},
            {"mininterval": -1},
        ]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                hddm(stream=io.StringIO(), **kwargs)

    def test_resize_clears_old_art_and_uses_compact_terminal_frame(self):
        stream = Terminal()
        theme = Theme(filled="OO\n==", empty="oo\n--")
        sizes = [os.terminal_size((80, 24)), os.terminal_size((18, 24))]
        with patch("hotdogdm._progress._terminal_size", side_effect=sizes):
            with hddm(total=10, stream=stream, mode="terminal", theme=theme) as bar:
                bar.update(3)
        text = stream.getvalue()
        self.assertIn("[" + "--" * 10 + "]", text)
        self.assertIn("\x1b[1A", text)
        self.assertTrue(text.endswith("[###.......] 30%\n"))

    def test_ascii_stream_can_render_a_unicode_theme(self):
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="ascii")
        with hddm(total=4, stream=stream, mode="terminal", desc="①②③④") as bar:
            bar.update(2)
        self.assertIn(b"???? [#####.....] 50%", raw.getvalue())

    def test_notebook_updates_existing_display_and_explicit_stream_wins(self):
        handle = MagicMock()
        theme = Theme(filled="\x1b[34m#", empty=".")
        ipython = SimpleNamespace(get_ipython=lambda: SimpleNamespace(kernel=object()))
        display = SimpleNamespace(DisplayHandle=MagicMock(return_value=handle))
        with patch.dict(sys.modules, {"IPython": ipython, "IPython.display": display}):
            with hddm(total=2, theme=theme, mininterval=0) as progress:
                progress.update()
            display.DisplayHandle.assert_called_once_with()
            handle.display.assert_called_once()
            handle.update.assert_called_once()
            self.assertEqual(
                handle.update.call_args.args[0]["text/plain"], "[#####.....] 50%"
            )
            stream = io.StringIO()
            self.assertEqual(list(hddm([1], theme=theme, stream=stream)), [1])
            display.DisplayHandle.assert_called_once_with()
            self.assertEqual(stream.getvalue().splitlines(), ["0%", "100%"])
