# Engineering notes for hotdogdm

hotdogdm reports the fraction of work completed by a Python job. On a large compute cluster, a user still needs one progress reading even when processes have different amounts of work and finish at different times.

## Public API and packaging

- **Names and docstrings.** PEP 8 covers naming and public interfaces. PEP 257 covers docstrings. When documenting a progress update, specify the unit of work, whether the argument is an increment or a cumulative count, and how the function handles invalid input. [PEP 8](https://peps.python.org/pep-0008/#public-and-internal-interfaces) · [PEP 257](https://peps.python.org/pep-0257/#multi-line-docstrings)
- **Compatibility.** Python's compatibility policy gives a useful example for hotdogdm. Renaming a parameter breaks callers that pass it by keyword. The project sets its own deprecation periods. [PEP 387](https://peps.python.org/pep-0387/)
- **Builds and versions.** PEP 517 defines the build interface, PEP 518 covers build dependencies, PEP 621 specifies project metadata, and PEP 440 covers version syntax and ordering. Check releases against the current PyPA specifications, declare the supported Python versions, and install the built wheel in a clean environment. Dependencies for a cluster transport can be packaged as an extra. [`pyproject.toml`](https://packaging.python.org/en/latest/specifications/pyproject-toml/) · [Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/) · [Package formats](https://packaging.python.org/en/latest/discussions/package-formats/)
- **Type annotations.** A package that ships inline annotations for users needs a `py.typed` marker. Check that the marker is present in the wheel. [Python typing specification and PEP 561](https://typing.python.org/en/latest/spec/distributing.html#packaging-type-information)

## Code review and design

During review, check whether the counter's name conveys its unit and whether a bug can be reproduced through the public API. Test percentage calculations independently of terminal output and communication between processes. That keeps changes to display formats and transports from affecting the arithmetic. [Google Engineering Practices](https://google.github.io/eng-practices/review/reviewer/looking-for.html) · [David Parnas on module boundaries](https://doi.org/10.1145/361598.361623)

ISO/IEC/IEEE 29148:2018 covers requirements engineering, ISO/IEC 25010:2023 provides a product quality model, and ISO/IEC/IEEE 42010:2022 covers architecture descriptions. For a significant design decision, describe the use case, record the alternatives, and identify a measurement that could test the assumptions behind the choice. [29148](https://standards.ieee.org/ieee/29148/6937/) · [25010](https://www.iso.org/standard/78176.html) · [42010](https://standards.ieee.org/ieee/42010/6846/)

## Terminal layout

Theme construction validates the artwork, measures its terminal width and prepares the cell rows. A refresh selects how many cells to fill and how much room is available for lettering. The output object owns cursor movement and clears the previous frame on resize. These boundaries let a theme change the appearance of a distributed job without changing its counter or when ranks communicate.

Each header character has its own drawing and width. User-supplied drawings can come from TOML or from a font renderer such as pyfiglet. Terminal columns are measured with `wcwidth`, including wide characters and multi-codepoint graphemes. [pyfiglet](https://github.com/pwaller/pyfiglet) · [wcwidth public API](https://wcwidth.readthedocs.io/en/latest/api.html)

## Distributed progress

1. **Calculate the job-wide percentage.** For disjoint shares measured in the same units and a known positive total, the percentage is `100 × Σ completed / Σ assigned`. If the application supplies one total for the entire job, use it directly as the denominator. When one process finishes 10 of 10 units and another has finished 0 of 90, the job is 10% complete. An unknown total can be displayed as a count. For whole percentages, reserve 100% for completion of all the work being counted.
2. **Keep updates local.** Update the local counter inside the compute loop. The application can collect cumulative counts and redraw the screen at different rates. If a report is delayed, the latest cumulative count is enough for the next report. With MPI, a reduction can deliver the sum to one rank at agreed points. Every rank in the communicator must call collectives in the same order, including ranks that have finished their local work. Starting a reduction on an arbitrary local update can leave peers waiting indefinitely. [MPI collective operations](https://www.mpi-forum.org/docs/mpi-5.0/mpi50-report.pdf#page=302) · [Nonblocking reduce](https://www.mpi-forum.org/docs/mpi-5.0/mpi50-report/node155.htm)
3. **Use one writer.** One process owns the job-wide display. It can refresh a line in an interactive terminal or append occasional status lines to a batch log. Under Slurm, `srun` collects task output by default and `sbatch` normally redirects standard output and error to the job's output file. [Slurm `srun`](https://slurm.schedmd.com/srun.html#SECTION_IO-REDIRECTION) · [Slurm `sbatch`](https://slurm.schedmd.com/sbatch.html#OPT_output)

## Testing at scale

The MPI adapter makes two collective calls on context entry, on each `sync()`, and on context exit. First, `Reduce` sends the totals and status flags to rank zero. After processing the result, rank zero uses `bcast` to tell the other ranks whether the operation succeeded. A slow log write on the root can therefore delay everyone. The application controls communication frequency through the placement of `sync()`. The `mininterval` option limits redraws. [MPI implementation](../src/hotdogdm/mpi.py)

Functional tests should cover unequal workloads, a rank with no assigned work, a counter with an unknown total, and an interrupted job. When an application reports an interruption, the display should retain the last known count and indicate the interruption. [ISO/IEC/IEEE 29119-4:2021 on test techniques](https://standards.ieee.org/ieee/29119-4/7500/)

To measure overhead, run the same workload with and without the bar at several process and node counts. Repeat the runs. Record elapsed time, the number of progress messages, log volume, and the time between completing work and displaying the update. Report the cluster size and local update frequency alongside the results. Set acceptable slowdown and display latency for the intended workload.
