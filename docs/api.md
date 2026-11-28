# hotdogdm API

## hddm

Import `hddm` from `hotdogdm` to wrap an iterable or open a manual counter.

```text
hddm(iterable=None, *, total=None, desc="", theme=None, config=None,
     stream=None, mode="auto", mininterval=0.2)
```

| Parameter | Meaning |
| --- | --- |
| `iterable` | The items to iterate over. Omit this for manual counting. |
| `total` | The total number of work units. Defaults to `len(iterable)` when a length is available. |
| `desc` | A task label. The large terminal frame puts it above the bar. |
| `theme` | A theme name or a `Theme` instance. Built-in names are `hotdog` (default), `beer`, `ascii`, and `hotdog_stand` (large ASCII art). |
| `config` | Path to a TOML theme file. When omitted, hotdogdm uses `HOTDOGDM_CONFIG` if set. |
| `stream` | The output text stream. Terminal output defaults to `sys.stderr`. |
| `mode` | One of `auto`, `terminal`, `notebook`, `log`, or `off`. In `auto` mode, output to a file is written one line at a time. |
| `mininterval` | Minimum time in seconds between intermediate display updates. |

An item counts when control returns to the iterator after the loop body. If the loop can exit early with `break`, use a manual counter and call `bar.update(n)` as soon as the work succeeds. Read `bar.completed` for the number of units counted so far. Leaving the context or calling `close()` displays the final count. The log shows `0/0` for an empty workload and a running count when the total is unknown.

## Theme

```python
from hotdogdm import Theme

blocks = Theme(filled="#", empty=".")
arcade = Theme.load("examples/themes.toml", name="arcade")
```

Pass either object to `hddm` with `theme=`. In the default frame, cells share the width of the widest row and the height of the taller drawing. Ten 18-column drawings use 182 columns including the brackets, plus room for the label, percentage and right margin. Resizing the terminal switches between the artwork, a single-line bar and a plain count as space permits.

To reuse an existing drawing, read its text into `Theme`. A space gives each pending cell a blank area the size of the drawing.

```python
from pathlib import Path

from hotdogdm import Theme, hddm

art = Path("hotdog.ans").read_text(encoding="utf-8")
with hddm(total=100, theme=Theme(filled=art, empty=" ")) as bar:
    bar.update(37)
```

For TOML, use triple single quotes for plain ASCII art with backslashes. To include terminal colors, use triple double quotes and spell the escape character as `\u001b`. Standard, bright, 256-color and RGB foreground and background colors are supported, as are bold and normal intensity. The loader rejects cursor commands and other terminal controls. Set `NO_COLOR=1` to keep the drawing in plain text. Jupyter also displays the plain drawing. [Examples](../examples/themes.toml)

### Large frames and lettering

Use `theme="hotdog_stand"` for the built-in hot dog drawing. For your own artwork, set `frame = "large"` in your theme and supply one drawing in `filled`. Its dimensions in terminal columns and rows set the size of the brackets, the gaps between cells, the white pending markers and the header. The task label sits above the left edge and the exact percentage above the right. When space is tight the terminal tries smaller lettering before switching to a compact progress bar. Logs keep the task label and percentage as ordinary text.

To replace the automatic markers, supply a drawing in `empty`. You can also supply `left` and `right` artwork for the two borders. A single-line border repeats down the side. A multiline border is centered vertically. Each entry under `glyphs` supplies the artwork for one character, including digits and the percent sign. Leading spaces are part of the drawing. If the font lacks a character in the task label, the terminal can display that label as ordinary text.

For example, 6-row cell art gets a one-line heading, 12-row art gets five-row letters, and 24- and 48-row cells get seven- and fourteen-row letters when space permits. Custom glyphs grow in whole steps from the size supplied. Characters whose marks or color changes cannot be repeated intact keep their original size.

The `hotdog_stand` drawing is 40 columns wide and 24 rows tall. Its full frame needs 431 columns and 31 rows, or 3448 × 496 pixels with 8 × 16 pixel character cells. At the same width, the hot dogs still fit in 25 rows with a one-line heading.

```toml
[themes.scoreboard]
frame = "large"
filled = '''
   .  .
  .  .
 .----.
 |####|))
 |####|))
 |####|'
 '----'
'''
empty = "."
left = "|"
right = "|"

[themes.scoreboard.glyphs]
"7" = '''
#####
   ##
  ##
 ##
##
'''
```

You can also supply characters from a font you already use with pyfiglet. Build the glyphs once and select the theme when opening the bar.

```python
from dataclasses import replace

from hotdogdm import Theme, hddm
from pyfiglet import Figlet

font = Figlet(font="standard")
glyphs = {ch: font.renderText(ch) for ch in set("Training0123456789%")}
theme = replace(Theme.load("examples/themes.toml", name="hotdog_stand"), glyphs=glyphs)

with hddm(total=100, desc="Training", theme=theme) as bar:
    bar.update(37)
```

This example uses the optional `pyfiglet` package. The built-in font ships with hotdogdm. [pyfiglet](https://github.com/pwaller/pyfiglet)

## mpi_progress

```python
from hotdogdm.mpi import mpi_progress

with mpi_progress(comm, local_total=local_total, desc="Processing") as bar:
    for batch in local_batches:
        for item in batch:
            process(item)
            bar.update()
        bar.sync()
```

`local_total` is the work assigned to the calling rank. `update(n)` increments its local count without network traffic. On `sync()`, rank zero receives the sum across ranks and updates the shared bar. The display options are the same as for `hddm`.

All ranks must enter the context, call `sync()`, and leave the context in the same order. In the example, every rank has the same number of batches, but a batch can be empty. [Runnable MPI example](../examples/mpi_batches.py)
