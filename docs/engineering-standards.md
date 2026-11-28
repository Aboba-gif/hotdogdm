# Design notes

## Counting completed work

`update(n)` adds `n` completed units. With a positive total, the displayed percentage is `100 * completed // total` and the number of filled cells is `10 * completed // total`. At 99% the tenth cell is still empty. Closing a bar early keeps the count reached so far. A known empty workload displays `0/0`. A local job with an unknown total displays the count.

## Terminal layout

Theme dimensions are measured in terminal columns. A wide character can occupy two columns, while an ANSI color sequence occupies none. The renderer leaves the rightmost column free to prevent the terminal from wrapping a full line. After a resize, the next refresh clears the previous drawing and lays out the new frame. [wcwidth](https://wcwidth.readthedocs.io/en/latest/api.html)

Layout tests check the smallest window that fits the drawing, then reduce its width or height by one. These cases catch unwanted line wraps and stale rows when the bar switches sizes. [Terminal tests](../tests/test_terminal_art.py) · [ISO/IEC/IEEE 29119-4, software test techniques](https://standards.ieee.org/ieee/29119-4/7500/)

## MPI

Each rank supplies a `local_total` in the same units. Rank zero divides the sum of completed work by the sum of assigned work. If one rank finishes its 10 units and another has finished 0 of 90, the job is 10% complete.

`update()` changes only the calling rank's counter. On context entry, `sync()` and context exit, all ranks call a blocking `Reduce`. Rank zero then broadcasts any error to its peers. All ranks participate in the same order, including ranks with zero work. A slow write on rank zero can delay the other ranks at the broadcast. Place `sync()` at shared points in the workload to control communication frequency. [MPI reduce](https://www.mpi-forum.org/docs/mpi-5.0/mpi50-report/node132.htm) · [MPI collective ordering](https://www.mpi-forum.org/docs/mpi-5.0/mpi50-report/node174.htm)

CI runs the MPI tests with four ranks on one runner. To measure overhead on a cluster, time the same workload with and without progress reporting. Record the node and rank counts, workload per rank, and frequency of `sync()` calls so others can repeat the comparison. [CI workflow](../.github/workflows/ci.yml) · [ISO/IEC 25010, product quality model](https://webstore.iec.ch/en/publication/90024)

## Public API and packaging

Callers pass options such as `desc`, `theme` and `mininterval` by keyword. Renaming one changes the public API even when its behavior stays the same. [API reference](api.md) · [PEP 8 on public interfaces](https://peps.python.org/pep-0008/#public-and-internal-interfaces) · [PEP 387 on compatibility](https://peps.python.org/pep-0387/)

`pyproject.toml` declares the supported Python versions, runtime dependencies and the optional MPI extra. The wheel includes inline annotations and a `py.typed` marker for downstream type checkers. CI builds the wheel and source distribution, checks their metadata and runs the unit tests against the installed wheel. [Project metadata](../pyproject.toml) · [PyPA metadata specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/) · [PEP 561](https://peps.python.org/pep-0561/)
