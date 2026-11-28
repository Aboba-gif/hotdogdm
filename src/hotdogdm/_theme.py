"""Load progress themes and lay out their ten cells in terminal columns."""

from __future__ import annotations

import os
import re
import tomllib
import unicodedata
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field, fields
from functools import cache
from importlib.resources import files
from itertools import islice
from pathlib import Path
from types import MappingProxyType
from typing import Literal, Self, TypeVar

from wcwidth import wcswidth

_SGR = re.compile(r"\x1b\[([0-9;]*)m")
_RESET = "\x1b[0m"
_WHITE = "\x1b[97m"
_Value = TypeVar("_Value", str, tuple[str, ...])


class _DefaultEmpty(str):
    """Keep an omitted artwork distinct from the same user-supplied string."""


_DEFAULT_EMPTY = _DefaultEmpty("▫️")


class _GlyphMap(Mapping[str, _Value]):
    """A read-only snapshot that dataclasses.asdict can export to an ordinary dict."""

    def __init__(self, snapshot: dict[str, _Value]) -> None:
        self._values: Mapping[str, _Value] = MappingProxyType(snapshot)

    def __getitem__(self, key: str) -> _Value:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __repr__(self) -> str:
        return repr(dict(self))

    def __deepcopy__(self, memo: dict[int, object]) -> dict[str, _Value]:
        # Values are strings or tuples of strings, so copying the table suffices.
        return dict(self)


def strip_colors(text: str) -> str:
    """Remove SGR sequences from previously validated artwork."""
    return _SGR.sub("", text)


def _apply_colors(parameters: str, active: dict[int, str]) -> None:
    """Track intensity (1), foreground (38), and background (48) across rows."""
    fields = (parameters or "0").split(";")
    if any(not item or len(item) > 3 for item in fields):
        raise ValueError("invalid ANSI color parameters")
    codes = iter(map(int, fields))
    for code in codes:
        if code == 0:
            active.clear()
        elif code == 1:
            active[1] = "\x1b[1m"
        elif code == 22:
            active.pop(1, None)
        elif code in (39, 49):
            active.pop(code - 1, None)
        elif 30 <= code <= 37 or 90 <= code <= 97:
            active[38] = f"\x1b[{code}m"
        elif 40 <= code <= 47 or 100 <= code <= 107:
            active[48] = f"\x1b[{code}m"
        elif code in (38, 48):
            mode = next(codes, None)
            if mode not in (2, 5):
                raise ValueError(
                    "ANSI extended colors require mode 2 (RGB) or 5 (palette)"
                )
            count = 3 if mode == 2 else 1
            values = list(islice(codes, count))
            if len(values) != count or max(values) > 255:
                raise ValueError("ANSI color components must be integers from 0 to 255")
            active[code] = f"\x1b[{code};{mode};" + ";".join(map(str, values)) + "m"
        else:
            raise ValueError(f"unsupported ANSI color code {code}")


@dataclass(frozen=True)
class _Art:
    rows: tuple[str, ...]
    width: int

    def pad(
        self, width: int, height: int, top: int, *, center: bool = False
    ) -> tuple[str, ...]:
        blank = (" " * width,)
        extra = width - self.width
        left = extra // 2 if center else 0
        middle = tuple(" " * left + row + " " * (extra - left) for row in self.rows)
        return blank * top + middle + blank * (height - len(middle) - top)


@dataclass(frozen=True)
class _CellSize:
    width: int
    height: int

    @property
    def gap(self) -> int:
        return max(1, (self.width + 10) // 20)

    def empty_marker(self) -> _Art:
        # A typical terminal row is about twice as tall as a column is wide.
        max_width = max(1, (self.width + 2) // 5)
        max_height = max(1, (self.height + 3) // 6)
        height = min(max_height, (max_width + 1) // 2)
        width = min(max_width, 2 * height)
        side = max(1, (width + 4) // 8)
        edge = max(1, (height + 2) // 4)
        cap = "#" * width
        inner = "#" * side + " " * (width - 2 * side) + "#" * side
        rows = tuple(
            _WHITE
            + (cap if min(i, height - 1 - i) < edge or width < 3 else inner)
            + _RESET
            for i in range(height)
        )
        return _Art(rows, width)


def _cell_rows(text: str, name: str) -> _Art:
    if not isinstance(text, str):
        raise ValueError(f"{name} must be a string")
    rows = []
    active: dict[int, str] = {}
    for line in text.removesuffix("\n").split("\n"):
        plain = strip_colors(line)
        if any(
            unicodedata.category(char) in {"Cc", "Cs", "Zl", "Zp"} for char in plain
        ):
            raise ValueError(f"{name} contains an unsupported control character")
        width = wcswidth(plain)
        if width < 0:
            raise ValueError(f"{name} contains text without a printable width")
        # Each row of a cell is printed next to a row from another cell.
        # Restore this cell's colors on entry and prevent bleed on exit.
        prefix = "".join(active.values())
        for match in _SGR.finditer(line):
            _apply_colors(match[1], active)
        rows.append((prefix + line + (_RESET if active else ""), width))
    max_width = max(width for _, width in rows)
    if not max_width:
        raise ValueError(f"{name} must occupy at least one terminal column")
    return _Art(tuple(row + " " * (max_width - w) for row, w in rows), max_width)


def _frame_side(
    art: _Art | None, height: int, size: _CellSize | None, *, left: bool
) -> _Art:
    if size is None:
        return _Art((("[" if left else "]"),) * height, 1)
    if art is not None:
        if len(art.rows) == 1:
            return _Art(art.rows * height, art.width)
        top = (height - len(art.rows)) // 2
        return _Art(art.pad(art.width, height, top), art.width)
    width = max(2, min((size.width * 3 + 10) // 20, (size.height + 2) // 4))
    stroke = max(1, (width + 1) // 3)
    cap = _WHITE + "#" * width + _RESET
    stem = _WHITE + "#" * stroke + _RESET
    gap = " " * (width - stroke)
    middle = stem + gap if left else gap + stem
    ends = (cap,) * stroke
    return _Art(ends + (middle,) * (height - 2 * stroke) + ends, width)


@dataclass(frozen=True)
class Theme:
    """Artwork for two cell states, with an optional large ASCII frame."""

    filled: str = "🌭"
    empty: str = _DEFAULT_EMPTY
    frame: Literal["plain", "large"] = field(default="plain", kw_only=True)
    left: str | None = field(default=None, kw_only=True)
    right: str | None = field(default=None, kw_only=True)
    glyphs: Mapping[str, str] = field(default_factory=dict, kw_only=True, hash=False)
    _rows: tuple[tuple[str, str, str, str], ...] = field(
        init=False, repr=False, compare=False
    )
    _width: int = field(init=False, repr=False, compare=False)
    _cell_height: int = field(init=False, repr=False, compare=False)
    _gap: str = field(init=False, repr=False, compare=False)
    _auto_empty: bool = field(init=False, repr=False)
    _glyph_rows: Mapping[str, tuple[str, ...]] = field(
        init=False, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        if self.frame not in ("plain", "large"):
            raise ValueError("frame must be 'plain' or 'large'")
        if not isinstance(self.glyphs, Mapping):
            raise ValueError("glyphs must map individual characters to artwork")
        glyphs = dict(self.glyphs)
        glyph_rows = {}
        for char, art in glyphs.items():
            if not isinstance(char, str) or len(char) != 1 or wcswidth(char) <= 0:
                raise ValueError("each glyph key must be one printable character")
            glyph_rows[char] = _cell_rows(art, f"glyphs[{char!r}]").rows
        object.__setattr__(self, "glyphs", _GlyphMap(glyphs))
        object.__setattr__(self, "_glyph_rows", _GlyphMap(glyph_rows))

        filled = _cell_rows(self.filled, "filled")
        large = self.frame == "large"
        auto_empty = large and isinstance(self.empty, _DefaultEmpty)
        object.__setattr__(self, "_auto_empty", auto_empty)
        empty = (
            _CellSize(filled.width, len(filled.rows)).empty_marker()
            if auto_empty
            else _cell_rows(self.empty, "empty")
        )
        left = None if self.left is None else _cell_rows(self.left, "left")
        right = None if self.right is None else _cell_rows(self.right, "right")
        if not large and (left is not None or right is not None):
            raise ValueError("custom borders require frame='large'")
        width = max(filled.width, empty.width)
        cell_height = max(len(filled.rows), len(empty.rows))
        height = max(
            cell_height,
            len(left.rows) if left else 0,
            len(right.rows) if right else 0,
            3 if large and (left is None or right is None) else 1,
        )
        size = _CellSize(width, cell_height) if large else None
        left = _frame_side(left, height, size, left=True)
        right = _frame_side(right, height, size, left=False)
        filled_top = (height - len(filled.rows)) // 2 if large else 0
        empty_top = (height - len(empty.rows)) // 2 if large else 0
        rows = zip(
            left.rows,
            filled.pad(width, height, filled_top, center=large),
            empty.pad(width, height, empty_top, center=large),
            right.rows,
            strict=True,
        )
        object.__setattr__(self, "_rows", tuple(rows))
        gap = " " * size.gap if size else ""
        object.__setattr__(self, "_gap", gap)
        object.__setattr__(self, "_cell_height", cell_height)
        object.__setattr__(
            self, "_width", left.width + 10 * width + 9 * len(gap) + right.width
        )

    def __reduce__(self) -> tuple[Callable[..., Theme], tuple[dict[str, object]]]:
        state = vars(self).copy()
        attributes = object.__getstate__(self)
        if isinstance(attributes, tuple):
            state.update(attributes[1])  # Slot values on a subclass.
        for entry in fields(Theme):
            if not entry.init:
                del state[entry.name]
        state["glyphs"] = dict(self.glyphs)
        return self._from_state, (state,)

    @classmethod
    def _from_state(cls, state: dict[str, object]) -> Self:
        theme = object.__new__(cls)
        Theme.__setstate__(theme, state)
        return theme

    def __setstate__(self, state: dict[str, object]) -> None:
        for name, value in state.items():
            object.__setattr__(self, name, value)
        # Version 0.2 stored just the cell strings and its own cached layout.
        if "glyphs" not in state:
            object.__setattr__(self, "glyphs", {})
        Theme.__post_init__(self)

    @property
    def _height(self) -> int:
        return len(self._rows)

    def _fits(self, width: int | None, height: int | None) -> bool:
        return (width is None or self._width <= width) and (
            height is None or self._height <= height
        )

    @classmethod
    def load(cls, path: str | Path, *, name: str | None = None) -> Theme:
        """Read a UTF-8 TOML theme file and select its default or a named theme."""
        with Path(path).open("rb") as stream:
            config = tomllib.load(stream)
        settings = config.get("hotdogdm", {})
        themes = config.get("themes", {})
        if not isinstance(settings, dict) or not isinstance(themes, dict):
            raise ValueError("hotdogdm and themes must be TOML tables")
        selected = name if name is not None else settings.get("theme", "hotdog")
        if not isinstance(selected, str) or not selected:
            raise ValueError("theme name must be a non-empty string")
        if selected not in themes:
            return _builtin_theme(selected)
        cells = themes[selected]
        required = {"filled", "empty"}
        allowed = required | {"frame", "glyphs", "left", "right"}
        if isinstance(cells, dict) and cells.get("frame") == "large":
            required = {"filled"}
        if not isinstance(cells, dict) or not required <= cells.keys() <= allowed:
            raise ValueError(
                f"invalid theme options in themes.{selected} (empty is optional for large frames)"
            )
        return cls(**cells)


_BUILTINS = {
    "hotdog": Theme(),
    "beer": Theme(filled="🍺"),
    "ascii": Theme(filled="#", empty="."),
}


@cache
def _builtin_theme(name: str) -> Theme:
    if name == "hotdog_stand":
        with files("hotdogdm").joinpath("hotdog_stand.toml").open("rb") as stream:
            return Theme(**tomllib.load(stream)["themes"][name])
    if name not in _BUILTINS:
        raise ValueError(f"Unknown theme {name!r}. Define it in a TOML config file.")
    return _BUILTINS[name]


def resolve_theme(
    theme: str | Theme | None = None, config: str | Path | None = None
) -> Theme:
    """Resolve a Theme object, explicit config path, or HOTDOGDM_CONFIG."""
    if isinstance(theme, Theme):
        return theme
    if theme is not None and not isinstance(theme, str):
        raise TypeError("theme must be a theme name or a Theme instance")
    path = config if config is not None else os.environ.get("HOTDOGDM_CONFIG")
    if path is not None:
        return Theme.load(path, name=theme)
    return _builtin_theme("hotdog" if theme is None else theme)


def render_bar(
    done: int,
    total: int,
    width: int | None,
    theme: Theme,
    *,
    height: int | None = None,
    ascii_only: bool = False,
) -> str:
    """Render ten cells within the given columns. Return empty text below 12 columns."""
    if width is not None and width < 12:
        return ""
    if ascii_only or not theme._fits(width, height):
        theme = _BUILTINS["ascii"]
    full = min(10, max(0, done * 10 // total)) if total else 10
    return "\n".join(
        left + theme._gap.join((filled,) * full + (empty,) * (10 - full)) + right
        for left, filled, empty, right in theme._rows
    )
