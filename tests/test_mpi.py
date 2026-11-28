import io
import unittest
from array import array
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import get_type_hints
from unittest.mock import patch

from hotdogdm.mpi import mpi_progress


class _Communicator:
    """Exercise matching blocking collectives without requiring an MPI runtime."""

    def __init__(self, rank, slots, barrier):
        self.rank = rank
        self.slots = slots
        self.barrier = barrier
        self.reductions = 0

    def Is_inter(self):
        return False

    def Get_rank(self):
        return self.rank

    def Get_size(self):
        return len(self.slots)

    def Reduce(self, send, result, root):
        self.reductions += 1
        self.slots[self.rank] = send
        self.barrier.wait()
        if self.rank == root:
            result[:] = array("Q", map(sum, zip(*self.slots, strict=True)))
        self.barrier.wait()

    def bcast(self, value, root):
        if self.rank == root:
            self.slots[root] = value
        self.barrier.wait()
        answer = self.slots[root]
        self.barrier.wait()
        return answer


class _RecordingBar:
    def __init__(self, *, total, desc):
        self.total = total
        self.completed = 0
        self.snapshots = []
        self.failed = None

    def __enter__(self):
        return self

    def update(self, n):
        self.completed += n
        self.snapshots.append(self.completed)

    def close(self, *, failed):
        self.failed = failed


class MPITests(unittest.TestCase):
    def run_ranks(self, worker, factory=_RecordingBar):
        slots = [None] * 3
        barrier = Barrier(len(slots), timeout=5)
        comms = [_Communicator(rank, slots, barrier) for rank in range(len(slots))]
        displays = []

        def create_display(**options):
            display = factory(**options)
            displays.append(display)
            return display

        def run(comm):
            try:
                worker(comm)
            except Exception as error:
                return error
            return None

        with patch("hotdogdm.mpi.hddm", side_effect=create_display):
            with ThreadPoolExecutor(max_workers=len(comms)) as pool:
                errors = list(pool.map(run, comms))
        return displays, errors, [comm.reductions for comm in comms]

    def test_weighted_global_progress_and_no_communication_on_update(self):
        def work(comm):
            local = [10, 90, 0][comm.rank]
            with mpi_progress(comm, local_total=local) as progress:
                if comm.rank == 0:
                    for _ in range(10):
                        progress.update()
                progress.sync()
                if comm.rank == 1:
                    progress.update(90)

        displays, errors, rounds = self.run_ranks(work)
        self.assertEqual(errors, [None] * 3)
        self.assertEqual(rounds, [3] * 3)
        (bar,) = displays
        self.assertEqual(
            (bar.total, bar.snapshots, bar.failed), (100, [10, 100], False)
        )

    def test_large_sum_and_partial_exit(self):
        def work(comm):
            with mpi_progress(comm, local_total=2**64 - 1) as progress:
                progress.update(2**63)

        (bar,), errors, _ = self.run_ranks(work)
        self.assertEqual(errors, [None] * 3)
        self.assertEqual(bar.total, 3 * (2**64 - 1))
        self.assertEqual(bar.snapshots, [3 * 2**63])
        self.assertFalse(bar.failed)

    def test_local_failure_propagates_without_an_extra_collective(self):
        def work(comm):
            with mpi_progress(comm, local_total=1) as progress:
                if comm.rank == 1:
                    progress.update(2)
                else:
                    progress.update()
                    progress.sync()

        (bar,), errors, rounds = self.run_ranks(work)
        self.assertIsInstance(errors[1], ValueError)
        self.assertIsInstance(errors[0], RuntimeError)
        self.assertIsInstance(errors[2], RuntimeError)
        self.assertEqual(rounds, [2] * 3)
        self.assertEqual((bar.completed, bar.failed), (2, True))

    def test_mismatched_sync_and_exit_release_all_participants(self):
        def work(comm):
            with mpi_progress(comm, local_total=2) as progress:
                if comm.rank == 1:
                    progress.sync()

        (bar,), errors, rounds = self.run_ranks(work)
        self.assertTrue(all("must match" in str(error) for error in errors))
        self.assertEqual(rounds, [2] * 3)
        self.assertTrue(bar.failed)

    def test_invalid_total_on_nonroot_fails_collectively(self):
        def work(comm):
            with mpi_progress(comm, local_total=-1 if comm.rank == 2 else 5):
                self.fail("entered with an invalid total")

        displays, errors, rounds = self.run_ranks(work)
        self.assertFalse(displays)
        self.assertTrue(all("local_total" in str(error) for error in errors))
        self.assertEqual(rounds, [1] * 3)

    def test_exception_during_count_conversion_releases_peers(self):
        class DeviceCount:
            def __index__(self):
                raise RuntimeError("cannot read device counter")

        def work(comm):
            total = DeviceCount() if comm.rank == 1 else 1
            with mpi_progress(comm, local_total=total):
                self.fail("invalid total should prevent entering")

        displays, errors, rounds = self.run_ranks(work)
        self.assertFalse(displays)
        self.assertEqual(rounds, [1] * 3)
        self.assertIsInstance(errors[1], RuntimeError)
        self.assertEqual(str(errors[1]), "cannot read device counter")
        self.assertTrue(all("local_total" in str(errors[i]) for i in (0, 2)))

    def test_public_annotations_resolve_without_initializing_mpi(self):
        hints = get_type_hints(mpi_progress)
        self.assertEqual(hints["local_total"], int)
        self.assertIn("display_options", hints)

    def test_root_rendering_error_propagates(self):
        class BrokenBar(_RecordingBar):
            def update(self, n):
                raise OSError("stream closed")

        def work(comm):
            with mpi_progress(comm, local_total=2) as progress:
                progress.sync()

        _, errors, rounds = self.run_ranks(work, BrokenBar)
        self.assertTrue(all("stream closed" in str(error) for error in errors))
        self.assertIsInstance(errors[0], OSError)
        self.assertEqual(rounds, [2] * 3)

    def test_unprintable_root_error_still_releases_peers(self):
        class UnprintableError(Exception):
            def __str__(self):
                raise ValueError("message unavailable")

        class BrokenBar(_RecordingBar):
            def update(self, n):
                raise UnprintableError()

        def work(comm):
            with mpi_progress(comm, local_total=2) as progress:
                progress.sync()

        _, errors, rounds = self.run_ranks(work, BrokenBar)
        self.assertIsInstance(errors[0], UnprintableError)
        self.assertTrue(all("UnprintableError" in str(error) for error in errors[1:]))
        self.assertEqual(rounds, [2] * 3)


class RealMPITests(unittest.TestCase):
    def setUp(self):
        try:
            from mpi4py import MPI
        except (ImportError, RuntimeError) as error:
            self.skipTest(str(error))
        self.comm = MPI.COMM_WORLD
        if self.comm.Get_size() < 2:
            self.skipTest("launch this test with mpiexec -n 3")

    def test_one_display_across_processes(self):
        comm = self.comm
        stream = io.StringIO()
        rank = comm.Get_rank()
        with mpi_progress(comm, local_total=rank, stream=stream) as progress:
            progress.sync()
            progress.update(rank)
        if rank == 0:
            self.assertIn("100%", stream.getvalue())
        else:
            self.assertEqual(stream.getvalue(), "")

    def test_communicator_can_be_reused_after_input_or_display_error(self):
        class DeviceCount:
            def __index__(self):
                raise RuntimeError("device is unavailable")

        class UnprintableError(Exception):
            def __str__(self):
                raise RuntimeError("message unavailable")

        class BrokenStream(io.StringIO):
            def write(self, data):
                raise UnprintableError()

        comm = self.comm
        expected = ValueError if comm.rank == 0 else RuntimeError
        with self.assertRaises(expected):
            with mpi_progress(comm, local_total=DeviceCount() if comm.rank == 1 else 2):
                self.fail("invalid total should prevent entering")
        with self.assertRaises(UnprintableError if comm.rank == 0 else RuntimeError):
            with mpi_progress(comm, local_total=2, stream=BrokenStream()):
                self.fail("broken stream should prevent entering")
        self.assertEqual(comm.allreduce(1), comm.size)

    def test_worker_exception_reaches_the_group(self):
        comm = self.comm
        stream = io.StringIO()
        with self.assertRaises(ValueError if comm.rank == 1 else RuntimeError):
            with mpi_progress(comm, local_total=1, stream=stream) as progress:
                if comm.rank == 1:
                    raise ValueError("worker failed")
                progress.update()
                progress.sync()
        if comm.rank == 0:
            self.assertIn("failed", stream.getvalue())
            self.assertNotIn("100%", stream.getvalue())
