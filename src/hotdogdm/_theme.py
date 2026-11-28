"""Load progress themes and lay out their ten cells in terminal columns."""

from __future__ import annotations

import os
import tomllib
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from wcwidth import wcswidth


def _cell_rows(text: str, name: str) -> list[tuple[str, int]]:
    if not isinstance(text, str):
        raise ValueError(f"{name} must be a string")
    rows = []
    for line in text.removesuffix("\n").split("\n"):
        if any(unicodedata.category(char) in {"Cc", "Cs", "Zl", "Zp"} for char in line):
            raise ValueError(f"{name} contains an unsupported control character")
        width = wcswidth(line)
        if width < 0:
            raise ValueError(f"{name} contains text without a printable width")
        rows.append((line, width))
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
    done: int, total: int, width: int | None, theme: Theme, *, ascii_only: bool = False
) -> str:
    """Render ten cells within the given columns. Return empty text below 12 columns."""
    if width is not None and width < 12:
        return ""
    if ascii_only or (width is not None and width < theme._width):
        theme = _BUILTINS["ascii"]
    full = min(10, max(0, done * 10 // total)) if total else 10
    return "\n".join(
        "[" + filled * full + empty * (10 - full) + "]" for filled, empty in theme._rows
    )
