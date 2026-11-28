![hotdogdm](https://raw.githubusercontent.com/Aboba-gif/hotdogdm/84dfdddad6e0f14ee32ae873914f1b1ef3ffa1a0/assets/hotdogdm-light.svg)

A ten-cell progress bar for Python loops. Each hot dog marks another 10% of the work. The percentage on the right updates between hot dogs.

```text
Loading [🌭🌭🌭▫️▫️▫️▫️▫️▫️▫️] 37%
```

```sh
python -m pip install hotdogdm
```

```python
from time import sleep
from hotdogdm import hddm

for _ in hddm(range(100), desc="Loading"):
    sleep(0.02)
```

The bar updates in place in a terminal or Jupyter notebook. For manual counting, use `with hddm(total=...) as bar` and call `bar.update(n)` as each chunk finishes. Set `theme="beer"` for beer mugs or supply multiline ASCII art in TOML. Wide terminals display ten drawings side by side, with support for ANSI colors. [Example themes](https://github.com/Aboba-gif/hotdogdm/blob/v0.2.0/examples/themes.toml)

For a distributed job, install `hotdogdm[mpi]` with an MPI runtime. Each rank counts its own work, and rank zero displays the combined progress when the ranks call `sync()`. [MPI example](https://github.com/Aboba-gif/hotdogdm/blob/main/examples/mpi_batches.py)
