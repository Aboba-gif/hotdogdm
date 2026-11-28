"""A seven-row ASCII alphabet for large terminal progress labels."""

from collections.abc import Mapping
from dataclasses import dataclass

from wcwidth import iter_graphemes, iter_sequences, wcswidth

from ._theme import strip_colors

_WHITE = "\x1b[1;97m"
_RESET = "\x1b[0m"

# Rows are written top to bottom. A dot is an empty pixel.
_GLYPHS = {
    " ": "... ... ... ... ... ... ...",
    "A": ".###. #...# #...# ##### #...# #...# #...#",
    "B": "####. #...# #...# ####. #...# #...# ####.",
    "C": ".#### #.... #.... #.... #.... #.... .####",
    "D": "####. #...# #...# #...# #...# #...# ####.",
    "E": "##### #.... #.... ####. #.... #.... #####",
    "F": "##### #.... #.... ####. #.... #.... #....",
    "G": ".#### #.... #.... #.### #...# #...# .###.",
    "H": "#...# #...# #...# ##### #...# #...# #...#",
    "I": "### .#. .#. .#. .#. .#. ###",
    "J": "..### ...#. ...#. ...#. ...#. #..#. .##..",
    "K": "#...# #..#. #.#.. ##... #.#.. #..#. #...#",
    "L": "#.... #.... #.... #.... #.... #.... #####",
    "M": "#...# ##.## #.#.# #...# #...# #...# #...#",
    "N": "#...# ##..# ##..# #.#.# #..## #..## #...#",
    "O": ".###. #...# #...# #...# #...# #...# .###.",
    "P": "####. #...# #...# ####. #.... #.... #....",
    "Q": ".###. #...# #...# #...# #.#.# #..#. .##.#",
    "R": "####. #...# #...# ####. #.#.. #..#. #...#",
    "S": ".#### #.... #.... .###. ....# ....# ####.",
    "T": "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    "U": "#...# #...# #...# #...# #...# #...# .###.",
    "V": "#...# #...# #...# #...# .#.#. .#.#. ..#..",
    "W": "#...# #...# #...# #...# #.#.# ##.## #...#",
    "X": "#...# #...# .#.#. ..#.. .#.#. #...# #...#",
    "Y": "#...# #...# .#.#. ..#.. ..#.. ..#.. ..#..",
    "Z": "##### ....# ...#. ..#.. .#... #.... #####",
    "a": "..... ..... .###. ....# .#### #...# .####",
    "b": "#.... #.... #.##. ##..# #...# ##..# #.##.",
    "c": ".... .... .### #... #... #... .###",
    "d": "....# ....# .##.# #..## #...# #..## .##.#",
    "e": "..... ..... .###. #...# ##### #.... .####",
    "f": "..## .#.. .#.. ###. .#.. .#.. .#..",
    "g": "..... .#### #...# #...# .#### ....# .###.",
    "h": "#.... #.... #.##. ##..# #...# #...# #...#",
    "i": "# . # # # # #",
    "j": "..# ... ..# ..# ..# #.# .#.",
    "k": "#... #... #..# #.#. ##.. #.#. #..#",
    "l": "##. .#. .#. .#. .#. .#. ..#",
    "m": "..... ..... ##.#. #.#.# #.#.# #.#.# #.#.#",
    "n": "..... ..... #.##. ##..# #...# #...# #...#",
    "o": "..... ..... .###. #...# #...# #...# .###.",
    "p": "..... #.##. ##..# #...# ####. #.... #....",
    "q": "..... .##.# #..## #...# .#### ....# ....#",
    "r": ".... .... #.## ##.. #... #... #...",
    "s": ".... .... .### #... .##. ...# ###.",
    "t": ".#.. .#.. ###. .#.. .#.. .#.. ..##",
    "u": "..... ..... #...# #...# #...# #..## .##.#",
    "v": "..... ..... #...# #...# #...# .#.#. ..#..",
    "w": "..... ..... #...# #...# #.#.# #.#.# .#.#.",
    "x": "..... ..... #...# .#.#. ..#.. .#.#. #...#",
    "y": "..... #...# #...# #...# .#### ....# .###.",
    "z": "..... ..... ##### ...#. ..#.. .#... #####",
    "0": ".###. #...# #..## #.#.# ##..# #...# .###.",
    "1": "..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.",
    "2": ".###. #...# ....# ...#. ..#.. .#... #####",
    "3": "####. ....# ....# .###. ....# ....# ####.",
    "4": "...#. ..##. .#.#. #..#. ##### ...#. ...#.",
    "5": "##### #.... #.... ####. ....# ....# ####.",
    "6": ".###. #.... #.... ####. #...# #...# .###.",
    "7": "##### ....# ...#. ..#.. ..#.. .#... .#...",
    "8": ".###. #...# #...# .###. #...# #...# .###.",
    "9": ".###. #...# #...# .#### ....# ....# .###.",
    "%": ".#...# #.#..# .#..#. ...#.. ..#.#. .#.#.# #...#.",
    ".": ". . . . . # #",
    ",": ".. .. .. .. .. .# #.",
    ":": ". . # . . # .",
    ";": ".. .. .# .. .. .# #.",
    "-": ".... .... .... #### .... .... ....",
    "_": "..... ..... ..... ..... ..... ..... #####",
    "+": "..... ..#.. ..#.. ##### ..#.. ..#.. .....",
    "=": "..... ..... ##### ..... ##### ..... .....",
    "/": "....# ....# ...#. ..#.. .#... #.... #....",
    "!": "# # # # # . #",
    "?": ".###. #...# ....# ...#. ..#.. ..... ..#..",
    "(": "..# .#. #.. #.. #.. .#. ..#",
    ")": "#.. .#. ..# ..# ..# .#. #..",
    '"': "#.# #.# #.# ... ... ... ...",
    "#": ".#.#. .#.#. ##### .#.#. ##### .#.#. .#.#.",
    "$": "..#.. .#### #.#.. .###. ..#.# ####. ..#..",
    "&": ".##.. #..#. #.#.. .#... #.#.# #..#. .##.#",
    "'": ".# .# #. .. .. .. ..",
    "*": "..... #.#.# .###. ##### .###. #.#.# .....",
    "<": "...# ..#. .#.. #... .#.. ..#. ...#",
    ">": "#... .#.. ..#. ...# ..#. .#.. #...",
    "@": ".###. #...# #.### #.#.# #.### #.... .####",
    "[": "### #.. #.. #.. #.. #.. ###",
    "\\": "#.... #.... .#... ..#.. ...#. ....# ....#",
    "]": "### ..# ..# ..# ..# ..# ###",
    "^": "..#.. .#.#. #...# ..... ..... ..... .....",
    "`": "#.. .#. ..# ... ... ... ...",
    "{": "..## .#.. .#.. #... .#.. .#.. ..##",
    "|": "# # # # # # #",
    "}": "##.. ..#. ..#. ...# ..#. ..#. ##..",
    "~": "..... ..... .#... #.#.# ...#. ..... .....",
}


_ALPHABET = {
    # Two columns make a roughly square pixel in a monospace terminal.
    char: tuple(row.replace("#", "##").replace(".", "  ") for row in pattern.split())
    for char, pattern in _GLYPHS.items()
}

_SHORT = {
    char: tuple(
        rows[y]
        for y in (
            (1, 2, 3, 4, 6)
            if not rows[0].strip() and char.islower()
            else (0, 1, 3, 5, 6)
        )
    )
    for char, rows in _ALPHABET.items()
}
# Keep the figures distinct at five rows, especially 2/3/5 and 0/8.
_SHORT.update(
    {
        char: tuple(
            row.replace("#", "##").replace(".", "  ") for row in pattern.split()
        )
        for char, pattern in {
            "0": "### #.# #.# #.# ###",
            "1": ".#. ##. .#. .#. ###",
            "2": "### ..# ### #.. ###",
            "3": "### ..# .## ..# ###",
            "4": "#.# #.# ### ..# ..#",
            "5": "### #.. ### ..# ###",
            "6": "### #.. ### #.# ###",
            "7": "### ..# .#. .#. .#.",
            "8": "### #.# ### #.# ###",
            "9": "### #.# ### ..# ###",
            "%": "##..# ##.#. ..#.. .#.## #..##",
        }.items()
    }
)


def _stretchable(rows: tuple[str, ...]) -> bool:
    for row in rows:
        if row.isascii():
            continue
        plain = strip_colors(row)
        clusters = tuple(iter_graphemes(plain))
        if any(wcswidth(g * 2) != 2 * wcswidth(g) for g in clusters):
            return False
        if "\x1b" in row:
            # A style change inside a cluster must stay attached to that cluster.
            # Such a glyph keeps its native size rather than separating its marks.
            parts = (
                g
                for segment, escape in iter_sequences(row)
                if not escape
                for g in iter_graphemes(segment)
            )
            if tuple(parts) != clusters:
                return False
    return True


def _stretch_row(row: str, scale: int) -> str:
    if scale == 1:
        return row
    return "".join(
        segment if escape else "".join(g * scale for g in iter_graphemes(segment))
        for segment, escape in iter_sequences(row)
    )


@dataclass(frozen=True)
class _Glyph:
    rows: tuple[str, ...]
    width: int
    scale: int
    custom: bool


@dataclass(frozen=True)
class _Label:
    glyphs: list[_Glyph]
    width: int
    height: int
    gap: int

    def draw(self, color: bool) -> tuple[str, ...]:
        columns = []
        for glyph in self.glyphs:
            top = self.height - len(glyph.rows) * glyph.scale
            rows = [" " * (glyph.width * glyph.scale)] * top
            for raw in glyph.rows:
                row = _stretch_row(raw, glyph.scale)
                if color and glyph.custom:
                    # The glyph may have reset its intensity or foreground.
                    row += _RESET + _WHITE
                rows.extend([row] * glyph.scale)
            columns.append(rows)
        separator = " " * self.gap
        return tuple(separator.join(row) for row in zip(*columns, strict=True)) or ("",)


def _measure(
    text: str,
    custom: Mapping[str, tuple[str, ...]],
    scale: int,
    width: int,
    height: int,
    alphabet: Mapping[str, tuple[str, ...]],
) -> _Label | None:
    """Measure the complete lettering before expanding any artwork."""
    if len(text) > width and text.isascii():
        return None
    if (not scale and not any(c in custom for c in text)) or any(
        c not in custom and c not in _ALPHABET for c in text
    ):
        # Preserve the shaping and order of literal text, including RTL scripts.
        size = wcswidth(text)
        return (
            _Label([_Glyph((text,), size, 1, False)], size, 1, 0)
            if size <= width
            else None
        )

    glyphs: list[_Glyph] = []
    used = 0
    tallest = 1
    for char in text:
        is_custom = char in custom
        if is_custom:
            rows = custom[char]
            size = wcswidth(strip_colors(rows[0]))
            factor = max(1, min(scale, 7 * scale // len(rows)))
            if factor > 1 and not _stretchable(rows):
                factor = 1
        elif scale:
            rows = alphabet[char]
            size = len(rows[0])
            factor = scale
        else:
            rows, size, factor = (char,), 1, 1
        used += size * factor + (scale if glyphs else 0)
        tallest = max(tallest, len(rows) * factor)
        if used > width or tallest > height:
            return None
        glyphs.append(_Glyph(rows, size, factor, is_custom))
    return _Label(glyphs, used, tallest, scale)


def large_header(
    desc: str,
    suffix: str,
    glyphs: Mapping[str, tuple[str, ...]],
    bar_width: int,
    available: int,
    max_height: int,
    *,
    cell_height: int = 24,
    color: bool = False,
) -> tuple[str, ...] | None:
    """Fit both labels above the art, using the largest suitable lettering."""
    if max_height < 1 or available < bar_width:
        return None

    def measure(
        scale: int,
        font: Mapping[str, tuple[str, ...]],
        alphabet: Mapping[str, tuple[str, ...]] = _ALPHABET,
    ) -> tuple[_Label, _Label] | None:
        right = _measure(suffix, font, scale, available, max_height, alphabet)
        if right is None:
            return None
        gap = max(1, scale) if desc else 0
        left = _measure(
            desc, font, scale, available - right.width - gap, max_height, alphabet
        )
        return (left, right) if left is not None else None

    # Tiny drawings use literal labels; medium drawings use a five-row font.
    ideal = max(1, (cell_height + 12) // 24) if cell_height >= 18 else 0
    scale = min(ideal, available, max_height)
    layout = measure(scale, glyphs) if scale else None
    if layout is None and scale:
        lower, upper = 1, scale - 1
        while lower <= upper:
            candidate = (lower + upper) // 2
            alternative = measure(candidate, glyphs)
            if alternative is None:
                upper = candidate - 1
            else:
                layout = alternative
                scale = candidate
                lower = candidate + 1
    if layout is None and cell_height >= 10:
        scale = 1
        layout = measure(scale, glyphs, _SHORT)
    if layout is None:
        scale = 0
        layout = measure(scale, glyphs)
    if layout is None:
        # Preserve the artwork when even a single custom glyph is too large.
        scale = 0
        layout = measure(scale, {})
    if layout is None:
        return None

    left, right = layout
    gap = max(1, scale) if desc else 0
    width = max(bar_width, left.width + gap + right.width)
    height = max(left.height, right.height)
    left_rows = (" " * left.width,) * (height - left.height) + left.draw(color)
    right_rows = (" " * right.width,) * (height - right.height) + right.draw(color)
    padding = " " * (width - left.width - right.width)
    rows = tuple(a + padding + b for a, b in zip(left_rows, right_rows, strict=True))
    if color:
        return tuple(_WHITE + row + _RESET for row in rows)
    return rows
