<h1 align="center">
  <br>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/hotdogdm-dark.svg">
    <img src="assets/hotdogdm-light.svg" width="390" alt="hotdogdm">
  </picture>
  <br>
</h1>

[![Python 3.11+](assets/badges/python.svg)](pyproject.toml)
[![types: py.typed](assets/badges/types.svg)](docs/api.md#hddm)
[![parallel: MPI](assets/badges/mpi.svg)](#mpi)
[![license: BSD-3-Clause](assets/badges/license.svg)](LICENSE)

**hotdogdm** is a Python progress bar for the terminal and Jupyter. Each 🌭 marks another 10% of the work. At 37%, the bar shows three hot dogs and `37%`.

[API reference](docs/api.md) · [Examples](examples/) · [Contributing](CONTRIBUTING.md)

![hotdogdm training progress from 0% to 100%](assets/hotdogdm-progress.gif)

```python
from time import sleep

from hotdogdm import hddm

for _ in hddm(range(100), desc="Training"):
    sleep(0.02)
```

The bar updates in place in a terminal or a Jupyter cell. Terminal output goes to `stderr`. Redirect it to a file to get progress updates as plain text, one per line.

## Installation

Requires Python 3.11 or later.

```sh
python -m pip install hotdogdm
```

To install from source, run `python -m pip install .` in the repository root.

## Manual updates

```python
from hotdogdm import hddm

with hddm(total=100) as bar:
    bar.update(37)
```

The bar stays at 37% when this block ends. When wrapping a generator, pass `total` if you know how many items it will yield. Without a total, `hddm` shows the number of items processed.

## Themes

Use `hddm(range(100), theme="beer")` for beer mugs. To use your own symbols, define a theme in `progress.toml`.

```toml
[hotdogdm]
theme = "blocks"

[themes.blocks]
filled = "#"
empty = "."
```

Pass `config="progress.toml"` to `hddm()` or set `HOTDOGDM_CONFIG` to the file path. For ASCII art, paste one drawing into `filled` and another into `empty`. The ten cells sit side by side and redraw in place. There is no fixed height limit. The terminal switches to a compact bar when the artwork does not fit.

The `hotdog_stand` example draws each hot dog with colored `@`, `#` and `%` characters. Each cell is 40 columns wide and 24 rows tall. A terminal with 408 columns can show all ten cells and the percentage through 100% without a label.

<img src="assets/hotdog-stand.png" width="240" alt="One filled cell, a curved hot dog with a red sausage and a yellow mustard zigzag drawn in ASCII">

[Watch all ten cells fill in a terminal](assets/hotdog-stand-progress.gif)

Save the [example config](examples/themes.toml) as `themes.toml` in your working directory.

```python
from hotdogdm import hddm

with hddm(total=100, theme="hotdog_stand", config="themes.toml") as bar:
    bar.update(37)
```

Hot dog artwork adapted from *Free Pixel Foods* by ghostpixxells, released under CC0. [Original artwork](https://ghostpixxells.itch.io/pixelfood) · [Using an existing artwork file](docs/api.md#theme)

## MPI

With an MPI runtime installed, run the four-process example from the repository root.

```sh
python -m pip install "hotdogdm[mpi]"
mpiexec -n 4 python examples/mpi_batches.py
```

Each rank passes its share of the workload as `local_total` to `mpi_progress()`. Call `update()` to count completed work locally. All ranks call `sync()` in the same order at the end of each stage, including ranks with no work in that stage. Rank 0 displays the overall percentage. [MPI example](examples/mpi_batches.py)
