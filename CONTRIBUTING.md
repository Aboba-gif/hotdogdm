# Contributing to hotdogdm

## Report a bug

Open an issue with a minimal example, the output you expected, and the output you saw. For terminal rendering issues, include the terminal name, its size in columns and rows, and the theme. For notebook issues, include your Jupyter frontend and version. For MPI issues, include the launch command and number of ranks. Report vulnerabilities privately. [Security policy](SECURITY.md)

## Test your changes

Run these commands from the repository root in a virtual environment with Python 3.11 or later.

```sh
python -m pip install -e . ruff mypy ipython typing-extensions
python -m ruff check src tests examples
python -m ruff format --check src tests examples
python -m mypy --python-version 3.11
python -m mypy --python-version 3.13
python -m unittest discover -s tests
```

If you change `hotdogdm.mpi`, run the tests with multiple processes. This requires an installed MPI implementation.

```sh
python -m pip install -e ".[mpi]"
mpiexec -n 4 python -m unittest discover -s tests -p test_mpi.py
```

## Open a pull request

Open a pull request against `main`. If GitHub asks for approval to run CI on your fork, a maintainer can start the checks.

Describe what changes for users and how you tested it. For a bug fix, include a regression test that fails on the previous version. For a visual change, it helps to show the bar at the same percentage before and after your change.
