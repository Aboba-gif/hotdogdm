# Contributing to hotdogdm

## Report a bug

Open an issue with a minimal example, the output you expected, and the output you saw. For display issues, include your terminal or Jupyter version, window width, and theme. For MPI issues, include the launch command and process count. To report a vulnerability, follow the [security policy](SECURITY.md).

## Test your changes

Run these commands from the repository root in a virtual environment with Python 3.11 or later.

```sh
python -m pip install -e . ruff mypy ipython typing-extensions
python -m ruff check src tests examples
python -m ruff format --check src tests examples
python -m mypy
python -m unittest discover -s tests
```

If you change `hotdogdm.mpi`, run the tests with multiple processes. This requires an installed MPI implementation.

```sh
python -m pip install -e ".[mpi]"
mpiexec -n 4 python -m unittest discover -s tests -p test_mpi.py
```

## Open a pull request

Fork the repository, make your changes on a branch in your fork, and open a pull request against `Aboba-gif/hotdogdm:main`. The first CI run from a new contributor needs a maintainer's approval. The required checks must pass before the changes can be merged.

Describe what changes for users and how you tested it. For a bug fix, include a regression test that fails on the previous version. For a visual change, it helps to show the bar at the same percentage before and after your change.
