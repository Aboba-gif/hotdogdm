"""Load progress themes and lay out their ten cells in terminal columns."""

from __future__ import annotations

import os
import re
import tomllib
import unicodedata
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path

from wcwidth import wcswidth

_SGR = re.compile(r"\x1b\[([0-9;]*)m")
_RESET = "\x1b[0m"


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


def _cell_rows(text: str, name: str) -> list[tuple[str, int]]:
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
    if not any(width for _, width in rows):
        raise ValueError(f"{name} must occupy at least one terminal column")
    return rows


@dataclass(frozen=True)
class Theme:
    """Artwork for one filled cell and one empty cell, each one or more lines."""

    filled: str = "🌭"
    empty: str = "▫️"
    _rows: tuple[tuple[str, str], ...] = field(init=False, repr=False, compare=False)
    _width: int = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        filled = _cell_rows(self.filled, "filled")
        empty = _cell_rows(self.empty, "empty")
        width = max(size for _, size in filled + empty)
        height = max(len(filled), len(empty))

        def pad(rows: list[tuple[str, int]]) -> list[str]:
            padded = [line + " " * (width - size) for line, size in rows]
            return padded + [" " * width] * (height - len(rows))

        object.__setattr__(
            self, "_rows", tuple(zip(pad(filled), pad(empty), strict=True))
        )
        object.__setattr__(self, "_width", 2 + 10 * width)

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
        if not isinstance(cells, dict) or set(cells) != {"filled", "empty"}:
            raise ValueError(f"themes.{selected} must define exactly filled and empty")
        return cls(filled=cells["filled"], empty=cells["empty"])


_BUILTINS = {
    "hotdog": Theme(),
    "beer": Theme(filled="🍺"),
    "ascii": Theme(filled="#", empty="."),
}


def _builtin_theme(name: str) -> Theme:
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
    if (
        ascii_only
        or (width is not None and width < theme._width)
        or (height is not None and len(theme._rows) > height)
    ):
        theme = _BUILTINS["ascii"]
    full = min(10, max(0, done * 10 // total)) if total else 10
    return "\n".join(
        "[" + filled * full + empty * (10 - full) + "]" for filled, empty in theme._rows
    )
