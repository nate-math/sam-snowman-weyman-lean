"""Register measurements here and document their inputs and output columns."""

import csv
from collections.abc import Callable
from pathlib import Path


def squares(output: Path, *, start: int, stop: int) -> None:
    """Write n and n_squared for n in the half-open range [start, stop)."""
    if type(start) is not int or type(stop) is not int or not 0 <= start <= stop:
        raise ValueError("expected integer bounds satisfying 0 <= start <= stop")

    print(f"Measuring squares for {stop - start} integers", flush=True)
    with (output / "squares.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("n", "n_squared"))
        for n in range(start, stop):
            writer.writerow((n, n * n))
            if (n - start + 1) % 100_000 == 0:
                print(f"Processed {n - start + 1:,} integers", flush=True)

    preview = output / "preview"
    preview.mkdir()
    with (preview / "first-rows.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("n", "n_squared"))
        writer.writerows((n, n * n) for n in range(start, min(stop, start + 10)))


EXPERIMENTS: dict[str, Callable[..., None]] = {"squares": squares}
