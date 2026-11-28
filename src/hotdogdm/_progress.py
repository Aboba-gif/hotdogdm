"""Iteration, counting and display of local progress."""

from __future__ import annotations

import math
import os
import shutil
import sys
from collections.abc import Callable, Iterable, Iterator, Sized
from operator import index
from pathlib import Path
from time import monotonic
from types import TracebackType
from typing import Generic, Literal, Never, Protocol, Self, TextIO
from unicodedata import category

from wcwidth import wcswidth

from ._theme import Theme, render_bar, resolve_theme, strip_colors

if sys.version_info >= (3, 13):
    from typing import TypeVar
else:
    from typing_extensions import TypeVar

T = TypeVar("T", default=Never)
Mode = Literal["auto", "terminal", "log", "notebook", "off"]


class _NotebookHandle(Protocol):
    def display(self, obj: dict[str, str], *, raw: bool) -> None: ...
    def update(self, obj: dict[str, str], *, raw: bool) -> None: ...


def _count(value: int, name: str) -> int:
    if isinstance(value, bool):
        raise TypeError(f"{name} must be an integer")
    number = index(value)
    if number < 0:
        raise ValueError(f"{name} must be non-negative")
    return number


def _error_description(error: BaseException) -> str:
    # A custom stream can raise an exception whose own __str__ fails.
    name = type(error).__name__
    try:
        return f"{name}: {error}"
    except BaseException:
        return name


def _in_notebook() -> bool:
    ipython = sys.modules.get("IPython")
    get_shell = getattr(ipython, "get_ipython", None)
    return get_shell is not None and getattr(get_shell(), "kernel", None) is not None


def _terminal_size(stream: TextIO) -> os.terminal_size:
    try:
        size = os.get_terminal_size(stream.fileno())
    except (AttributeError, OSError, ValueError):
        return shutil.get_terminal_size()
    if size.columns > 0 and size.lines > 0:
        return size
    fallback = shutil.get_terminal_size()
    return os.terminal_size(
        (size.columns or fallback.columns, size.lines or fallback.lines)
    )


def _cursor_motion_available(stream: TextIO) -> bool:
    if sys.platform != "win32":
        return True
    # Legacy Windows consoles can redraw one line with a carriage return.
    import ctypes
    import msvcrt

    try:
        handle = msvcrt.get_osfhandle(stream.fileno())
    except (AttributeError, OSError, ValueError):
        return True
    mode = ctypes.c_ulong()
    if not ctypes.windll.kernel32.GetConsoleMode(
        ctypes.c_void_p(handle), ctypes.byref(mode)
    ):
        return True
    return bool(mode.value & 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING


class _Output:
    def __init__(self, stream: TextIO | None, mode: Mode):
        self.stream = sys.stderr if stream is None else stream
        if mode == "auto":
            if stream is None and _in_notebook():
                mode = "notebook"
            elif self.stream is None:
                mode = "off"
            elif self.stream.isatty() and os.environ.get("TERM") != "dumb":
                mode = "terminal"
            else:
                mode = "log"
        if mode not in {"terminal", "log", "notebook", "off"}:
            raise ValueError(f"Unknown display mode: {mode!r}")
        if self.stream is None and mode in {"terminal", "log"}:
            raise ValueError(
                f"mode={mode!r} requires a stream when sys.stderr is unavailable"
            )
        self.mode = mode
        self.handle: _NotebookHandle | None = None
        if mode == "notebook":
            if not _in_notebook():
                raise RuntimeError("notebook mode requires an active IPython kernel")
            from IPython.display import DisplayHandle

            make_handle: Callable[[], _NotebookHandle] = DisplayHandle
            self.handle = make_handle()
        self.cursor_motion = mode == "terminal" and _cursor_motion_available(
            self.stream
        )
        self.color = self.cursor_motion and not os.environ.get("NO_COLOR")
        self.previous_widths: list[int] = []
        self.last_frame: str | None = None

    def size(self) -> os.terminal_size | None:
        return _terminal_size(self.stream) if self.mode == "terminal" else None

    def write(self, frame: str, size: os.terminal_size | None) -> None:
        if self.last_frame == frame:
            return
        if self.mode == "notebook":
            assert self.handle is not None
            publish = (
                self.handle.display if self.last_frame is None else self.handle.update
            )
            publish({"text/plain": frame}, raw=True)
        elif self.mode == "terminal":
            assert size is not None
            rows = frame.split("\n")
            widths = [wcswidth(strip_colors(row)) for row in rows]
            if self.cursor_motion:
                old_rows = sum(
                    max(1, (width + size.columns - 1) // size.columns)
                    for width in self.previous_widths
                )
                old_rows = min(old_rows, size.lines)
                clear = "\r"
                if old_rows:
                    clear = "\r\x1b[2K" + "\x1b[1A\r\x1b[2K" * (old_rows - 1)
                output = clear + "\r\n".join(rows)
            else:
                old_width = self.previous_widths[0] if self.previous_widths else 0
                old_width = min(old_width, size.columns - 1)
                output = "\r" + frame + " " * max(0, old_width - widths[0])
            self.stream.write(output)
            self.stream.flush()
            self.previous_widths = widths
        elif self.mode == "log":
            self.stream.write(frame + "\n")
            self.stream.flush()
        self.last_frame = frame

    def finish(self) -> None:
        if self.mode == "terminal" and self.last_frame is not None:
            self.stream.write("\n")
            self.stream.flush()


class hddm(Generic[T]):
    """Display progress for an iterable or a manually updated count.

    total defaults to len(iterable) when available. Without a total, the
    display shows a count. A known empty workload is displayed as 0/0.
    Iteration counts an item when control returns from the loop body. For an
    exact count across an early break, call update() after each successful
    unit in a manual context.

    mode="auto" selects a terminal bar, a Jupyter display, or line-oriented
    logs. Use stream= to redirect output, including in a notebook. The
    default stream outside Jupyter is stderr. Set mode to "terminal", "log",
    "notebook", or "off" to select a mode explicitly. mininterval sets the
    minimum seconds between intermediate frames. close() flushes the result.

    theme accepts a Theme object or a name from the built-ins or a TOML
    configuration. Set config to its path or define HOTDOGDM_CONFIG.
    """

    def __init__(
        self,
        iterable: Iterable[T] | None = None,
        *,
        total: int | None = None,
        desc: str = "",
        theme: str | Theme | None = None,
        config: str | Path | None = None,
        stream: TextIO | None = None,
        mode: Mode = "auto",
        mininterval: float = 0.2,
    ):
        if total is None and isinstance(iterable, Sized):
            try:
                total = len(iterable)
            except (OverflowError, TypeError):
                pass
        self._total = None if total is None else _count(total, "total")
        if not isinstance(desc, str):
            raise TypeError("desc must be a string")
        if any(category(char) in {"Cc", "Cs", "Zl", "Zp"} for char in desc):
            raise ValueError("desc must be a single line without control characters")
        if not math.isfinite(mininterval) or mininterval < 0:
            raise ValueError("mininterval must be finite and non-negative")
        self._iterable = iterable
        self._desc = desc
        self._output = _Output(stream, mode)
        self._theme = (
            None if self._output.mode == "off" else resolve_theme(theme, config)
        )
        self._mininterval = mininterval
        self._completed = 0
        self._closed = False
        self._entered = False
        self._next_render = 0.0
        self._render()

    @property
    def completed(self) -> int:
        """Return the number of units counted so far."""
        return self._completed

    @property
    def total(self) -> int | None:
        """Return the declared workload, or None for an unsized workload."""
        return self._total

    def __enter__(self) -> Self:
        if self._closed or self._entered:
            raise RuntimeError("progress context cannot be entered again")
        self._entered = True
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc is None:
            self.close()
        else:
            self._close_on_error(exc)

    def __iter__(self) -> Iterator[T]:
        if self._iterable is None:
            raise TypeError("manual progress has no iterable")
        if self._closed:
            raise RuntimeError("progress is closed")
        try:
            for item in self._iterable:
                if self._total is not None and self._completed >= self._total:
                    raise ValueError("iterable contains more units than total")
                yield item
                self.update()
        except GeneratorExit:
            raise
        except BaseException as error:
            self._close_on_error(error)
            raise
        finally:
            if not self._entered:
                self.close()

    def update(self, n: int = 1) -> None:
        """Count n additional completed units. A known total is an upper bound."""
        if self._closed:
            raise RuntimeError("progress is closed")
        updated = self._completed + _count(n, "n")
        if self._total is not None and updated > self._total:
            raise ValueError("completed units would exceed total")
        self._completed = updated
        if self._output.mode != "off" and monotonic() >= self._next_render:
            self._render()

    def close(self, *, failed: bool = False) -> None:
        """Flush the current count once. An interrupted workload keeps its count."""
        if not self._closed:
            self._closed = True
            self._render(failed=failed)
            self._output.finish()

    def _close_on_error(self, error: BaseException) -> None:
        try:
            self.close(failed=True)
        except Exception as display_error:
            error.add_note(
                f"Could not report final progress: {_error_description(display_error)}"
            )

    def _large_frame(
        self, size: os.terminal_size, desc: str, suffix: str, encoding: str | None
    ) -> str | None:
        from ._letters import large_header

        theme = self._theme
        assert theme is not None and self._total
        available = size.columns - 1
        if not self._output.cursor_motion or not theme._fits(available, size.lines):
            return None
        header = large_header(
            desc,
            suffix,
            theme._glyph_rows,
            theme._width,
            available,
            size.lines - theme._height,
            cell_height=theme._cell_height,
            color=self._output.color,
        )
        if header is None:
            return None
        bar = render_bar(
            self._completed,
            self._total,
            available,
            theme,
            height=size.lines - len(header),
        )
        frame = "\n".join((*header, bar))
        if not self._output.color:
            frame = strip_colors(frame)
        if encoding:
            try:
                frame.encode(encoding)
            except UnicodeEncodeError:
                return None
        return frame

    def _render(self, *, failed: bool = False) -> None:
        if self._output.mode == "off":
            return
        assert self._theme is not None
        self._next_render = monotonic() + self._mininterval
        size = self._output.size()
        if self._total is None:
            suffix = str(self._completed)
        elif self._total == 0:
            suffix = "0/0"
        else:
            suffix = f"{self._completed * 100 // self._total}%"
        if failed:
            suffix += " failed"
        desc = self._desc
        encoding = getattr(self._output.stream, "encoding", None)
        large = self._theme.frame == "large"
        if size is not None and len(desc) >= size.columns and desc.isascii():
            # Even the smallest glyph for a printable ASCII character uses one
            # column. Skip every font and the encoding round trip for this label.
            desc = ""
        if size is not None and large and self._total:
            frame = self._large_frame(size, desc, suffix, encoding)
            if frame is not None:
                self._output.write(frame, size)
                return
        if encoding and self._output.mode != "notebook":
            # Measure the literal label as the stream will display it. Art labels
            # above may replace a Unicode character with an ASCII drawing.
            desc = desc.encode(encoding, errors="replace").decode(encoding)
        remaining = None
        if size is not None:
            # Leave the right margin unused to avoid terminal-dependent wrapping.
            usable = max(0, size.columns - 1)
            if len(suffix) > usable:
                suffix = ("!" if failed else ".") if usable else ""
            remaining = usable - len(suffix)
            if wcswidth(desc) + 1 > remaining:
                desc = ""
            remaining -= (wcswidth(desc) + 1 if desc else 0) + 1

        bar = ""
        if self._total and self._output.mode != "log":
            height = None
            if size is not None:
                height = size.lines if self._output.cursor_motion else 1
            bar = render_bar(
                self._completed,
                self._total,
                remaining,
                self._theme,
                height=height,
                ascii_only=large and size is not None,
            )
            if not self._output.color:
                bar = strip_colors(bar)
        if bar and self._total and encoding and self._output.mode != "notebook":
            try:
                bar.encode(encoding)
            except UnicodeEncodeError:
                bar = render_bar(
                    self._completed,
                    self._total,
                    remaining,
                    self._theme,
                    ascii_only=True,
                )
        lines = bar.split("\n")
        lines[0] = " ".join(part for part in (desc, lines[0], suffix) if part)
        if len(lines) > 1 and desc:
            indent = " " * (wcswidth(desc) + 1)
            lines[1:] = [indent + line for line in lines[1:]]
        self._output.write("\n".join(lines), size)
