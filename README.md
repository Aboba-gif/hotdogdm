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

[API reference](docs/api.md) · [Giant ASCII hot dogs](#giant-ascii-hot-dogs) · [Examples](examples/) · [Contributing](CONTRIBUTING.md)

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

## Giant ASCII hot dogs

If you love ASCII art and have a 4K or ultrawide monitor, try `hotdog_stand`. While your code runs, ten giant hot dogs fill your terminal one by one.

```python
from time import sleep

from hotdogdm import hddm

for _ in hddm(
    range(100),
    desc="Training",
    theme="hotdog_stand",
    mininterval=0,
):
    sleep(0.06)
```

[![Training from 0% to 100%, one percent per frame](assets/hotdog-stand-training-smooth.gif)](assets/hotdog-stand-training-smooth.gif)

[Still frame at 37%](assets/hotdog-stand-37.png) · [One hot dog at full size](assets/hotdog-stand.png)

The full-size demo needs **431 columns and 31 rows**. In an 80 × 24 terminal, the same code shows a single line such as `Training [###.......] 37%`. On Linux or WSL, `stty size` prints rows first, then columns. [Layout and sizing](docs/api.md#large-frames-and-lettering)

If you draw your own hot dog, use these sizes as a guide. Each entry is the **width × height of one drawing in characters**. The estimates assume a full-screen terminal with 8 × 16 pixel character cells.

| Screen | Room to spare | Widest that fits at this aspect ratio |
| --- | --- | --- |
| Full HD · 1920 × 1080 | **20 × 12** | 22 × 13 |
| QHD · 2560 × 1440 | **27 × 16** | 29 × 17 |
| Ultrawide · 3440 × 1440 | **35 × 21** | 39 × 23 |
| 4K · 3840 × 2160 | **40 × 24** (as in the GIF) | 44 × 26 |

To customize the drawing, copy the [hotdog_stand theme](src/hotdogdm/hotdog_stand.toml) and pass the file path with `config=`. Hot dog artwork adapted from *Free Pixel Foods* by ghostpixxells (CC0). [Original artwork](https://ghostpixxells.itch.io/pixelfood)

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

Pass `config="progress.toml"` to `hddm()` or set `HOTDOGDM_CONFIG` to the file path. The two symbols can also be multiline drawings. The terminal lays out ten cells side by side and switches to a compact bar if they do not fit.

## MPI

With an MPI runtime installed, run the four-process example from the repository root.

```sh
python -m pip install "hotdogdm[mpi]"
mpiexec -n 4 python examples/mpi_batches.py
```

Each rank passes its share of the workload as `local_total` to `mpi_progress()`. Call `update()` to count completed work locally. All ranks call `sync()` in the same order at the end of each stage, including ranks with no work in that stage. Rank 0 displays the overall percentage. [MPI example](examples/mpi_batches.py)
