"""Run with mpiexec -n 4 python examples/mpi_batches.py after installing hotdogdm[mpi]."""

from time import sleep

from mpi4py import MPI

from hotdogdm.mpi import mpi_progress


def main() -> None:
    comm = MPI.COMM_WORLD
    # Rank zero has no local work. Every rank participates in all four epochs.
    batches = [comm.rank * (epoch + 1) for epoch in range(4)]
    with mpi_progress(
        comm, local_total=sum(batches), desc="Batches", mininterval=0
    ) as bar:
        for count in batches:
            for _ in range(count):
                sleep(0.01)
                bar.update()
            bar.sync()


if __name__ == "__main__":
    main()
