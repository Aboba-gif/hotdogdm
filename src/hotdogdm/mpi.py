"""One progress display for an MPI intracommunicator, driven by all ranks."""

from __future__ import annotations

from array import array
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Protocol, TextIO, TypedDict, Unpack

from ._progress import Mode, _count, _error_description, hddm
from ._theme import Theme

__all__ = ["MPIProgress", "mpi_progress"]

_LOW_WORD = (1 << 32) - 1
_MAX_LOCAL_TOTAL = (1 << 64) - 1


class _Communicator(Protocol):
    """Operations used from mpi4py.MPI.Intracomm, without importing MPI at runtime."""

    def Is_inter(self) -> bool: ...
    def Get_rank(self) -> int: ...
    def Get_size(self) -> int: ...
    def Reduce(
        self, send: array[int], recv: array[int] | None, /, *, root: int
    ) -> None: ...
    def bcast(self, message: str | None, /, *, root: int) -> str | None: ...


class _DisplayOptions(TypedDict, total=False):
    theme: str | Theme | None
    config: str | Path | None
    stream: TextIO | None
    mode: Mode
    mininterval: float


def _reduce(comm: _Communicator, value: int, *flags: bool) -> array[int] | None:
    # Two 32-bit words summed independently fit even for a full MPI group of
    # C-int ranks. Recombining in Python also preserves totals above 2**64.
    send = array("Q", (value & _LOW_WORD, value >> 32, *flags))
    result = array("Q", [0]) * len(send) if comm.Get_rank() == 0 else None
    comm.Reduce(send, result, root=0)  # mpi4py defaults to MPI.SUM
    return result


@contextmanager
def _share_root_error(
    comm: _Communicator, local_error: BaseException | None = None
) -> Iterator[None]:
    """Only rank zero runs fallible rendering code inside this context."""
    message = None
    try:
        yield
    except BaseException as error:
        message = _error_description(error)
        if local_error is None:
            local_error = error
    message = comm.bcast(message, root=0)
    if local_error is not None:
        raise local_error
    if message is not None:
        raise RuntimeError(f"MPI progress: {message}")


class MPIProgress:
    """Local counter belonging to an open mpi_progress() context."""

    def __init__(
        self, comm: _Communicator, local_total: int, display: hddm[Any] | None
    ):
        self._comm = comm
        self._total = local_total
        self._display = display
        self._completed = 0
        self._active = True

    @property
    def completed(self) -> int:
        """Number of units of work completed on the calling rank."""
        return self._completed

    def update(self, n: int = 1) -> None:
        """Record completed local units. This call performs no communication."""
        if not self._active:
            raise RuntimeError("MPI progress is closed")
        completed = self._completed + _count(n, "n")
        if completed > self._total:
            raise ValueError("completed work exceeds local_total")
        self._completed = completed

    def sync(self) -> None:
        """Collect one global snapshot. All ranks must call in the same order."""
        if not self._active:
            raise RuntimeError("MPI progress is closed")
        self._checkpoint(closing=False)

    def _checkpoint(self, *, closing: bool, failed: bool = False) -> None:
        # Once a collective or the renderer fails, unwinding the context must
        # never issue a second collective that peers have already left.
        self._active = False
        result = _reduce(self._comm, self._completed, closing, failed)
        with _share_root_error(self._comm):
            if result is not None:
                assert self._display is not None  # Only rank zero receives a result.
                low, high, closing_count, failed_count = result
                completed = low + (high << 32)
                self._display.update(completed - self._display.completed)
                mixed_phases = 0 < closing_count < self._comm.Get_size()
                if closing_count:
                    self._display.close(failed=bool(failed_count or mixed_phases))
                if failed_count:
                    raise RuntimeError(
                        "a rank exited the progress context with an exception"
                    )
                if mixed_phases:
                    raise RuntimeError(
                        "sync() and context exit must match on all ranks"
                    )
        self._active = not closing


@contextmanager
def mpi_progress(
    comm: _Communicator,
    *,
    local_total: int,
    desc: str = "",
    **display_options: Unpack[_DisplayOptions],
) -> Iterator[MPIProgress]:
    """Display the fraction of completed units across disjoint rank-local jobs.

    Enter, sync and exit are collective. All ranks, including those with zero
    work, must reach these points in the same order. update() is always local.
    local_total is the calling rank's share, from 0 through 2**64 - 1.
    Only rank zero opens the configured display. An orderly premature exit
    retains the last actual count. A failed rank must still participate in
    the final collective for its peers to receive the error.
    """
    if comm.Is_inter():
        raise ValueError("mpi_progress requires an intracommunicator")
    input_error = None
    try:
        total = _count(local_total, "local_total")
        if total > _MAX_LOCAL_TOTAL:
            raise ValueError("local_total must fit in an unsigned 64-bit integer")
    except BaseException as error:
        # __index__ may raise an arbitrary exception. This rank must still
        # participate in the same collectives as its peers before re-raising.
        total, input_error = 0, error
    result = _reduce(comm, total, input_error is not None)
    display = None
    with _share_root_error(comm, input_error):
        if result is not None:
            low, high, invalid_count = result
            if invalid_count:
                raise ValueError(
                    "each local_total must be an integer in [0, 2**64 - 1]"
                )
            display = hddm(total=low + (high << 32), desc=desc, **display_options)
            display.__enter__()
    progress = MPIProgress(comm, total, display)
    try:
        yield progress
    except BaseException as error:
        if progress._active:
            try:
                progress._checkpoint(closing=True, failed=True)
            except Exception as report_error:
                error.add_note(f"MPI progress: {_error_description(report_error)}")
        raise
    else:
        if progress._active:
            progress._checkpoint(closing=True)
