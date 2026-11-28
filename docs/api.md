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
| `desc` | A label to the left of the bar. |
| `theme` | A theme name or a `Theme` instance. Built-in names are `hotdog`, `beer`, and `ascii`. |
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

Pass either object to `hddm` with `theme=`. Each cell is as tall as the taller drawing and as wide as the widest row. Shorter rows are padded. Ten 18-column drawings need 182 columns including the brackets, plus room for the label, percentage and right margin. A terminal with enough rows and columns redraws the same block in place. If the window gets too small, the next refresh switches to a single-line ASCII bar or just the count.

To reuse an existing drawing, read its text into `Theme`. A space gives each pending cell a blank area the size of the drawing.

```python
from pathlib import Path

from hotdogdm import Theme, hddm

art = Path("hotdog.ans").read_text(encoding="utf-8")
with hddm(total=100, theme=Theme(filled=art, empty=" ")) as bar:
    bar.update(37)
```

For TOML, use triple single quotes for plain ASCII art with backslashes. To include terminal colors, use triple double quotes and spell the escape character as `\u001b`. Standard, bright, 256-color and RGB foreground and background colors are supported, as are bold and normal intensity. The loader rejects cursor commands and other terminal controls. Set `NO_COLOR=1` to keep the drawing in plain text. Jupyter also displays the plain drawing. [Examples](../examples/themes.toml)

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
