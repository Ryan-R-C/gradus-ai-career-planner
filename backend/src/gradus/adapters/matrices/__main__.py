"""Matrix validation command (RN-404, task 02.6).

    uv run python -m gradus.adapters.matrices [--data DATA_DIR]

Reads every `<DATA_DIR>/matrices/<ID>/<version>.yaml` with `YamlMatrixRepository`, checks the
ESCO and CBO codes against the local copies in `<DATA_DIR>/references/` and takes the
competency limits from `config.py` (and their environment variables). It prints how many
matrices are valid and, for each file that was not loaded, one line per error with the file,
the field path and the code, never a value copied from the file (RN-804).

`DATA_DIR` defaults to `../data`, which is the repository's `data/` when the command runs from
`backend/`, as in CI.

Exit codes: 0 when every file is a valid curated matrix (also when there is no matrix yet); 1
when some file has an error, which includes a DRAFT matrix in `data/matrices/` (drafts are
generated, never kept there); 2 when the command cannot validate at all: the matrices folder is
missing, a parameter is invalid or a local copy the matrices need is missing (RN-405).
"""

import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TextIO

from gradus.adapters.matrices.reader import MatrixFileError
from gradus.adapters.matrices.yaml_repository import YamlMatrixRepository
from gradus.adapters.references.local import LocalReferences
from gradus.config import InvalidParameter, load_parameters
from gradus.ports.references import MissingLocalCopy

DEFAULT_DATA_DIR = Path("..") / "data"
"""The repository's `data/` seen from `backend/`, where CI runs the command."""

EXIT_OK = 0
EXIT_INVALID = 1
EXIT_CANNOT_VALIDATE = 2


def format_error(error: MatrixFileError) -> str:
    """One line per error: file, field path, code, layer and, for YAML errors, the line."""
    path = ".".join(error.path) or "<file>"
    line = "" if error.line is None else f" (line {error.line})"
    return f"{error.file}: {path}: {error.code} [{error.layer.value}]{line}"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m gradus.adapters.matrices",
        description="Validates the curated matrices in data/matrices/ (RN-404).",
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help="the data/ folder, with matrices/ and references/ (default: ../data)",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    environment: Mapping[str, str] | None = None,
    out: TextIO | None = None,
) -> int:
    """RN-404: validates every matrix file and returns the exit code."""
    arguments = _parser().parse_args(argv)
    output = sys.stdout if out is None else out
    data: Path = arguments.data
    try:
        parameters = load_parameters(os.environ if environment is None else environment)
        repository = YamlMatrixRepository(
            data / "matrices",
            references=LocalReferences(data / "references"),
            min_competencies=parameters.min_matrix_competencies,
            max_competencies=parameters.max_matrix_competencies,
        )
    except (NotADirectoryError, InvalidParameter, MissingLocalCopy) as exc:
        output.write(f"Matrices (RN-404): cannot validate: {exc}\n")
        return EXIT_CANNOT_VALIDATE

    valid = repository.list_matrices()
    invalid_files = sorted({error.file for error in repository.errors})
    output.write(
        f"Matrices (RN-404): {len(valid)} valid matrix ID(s), "
        f"{len(invalid_files)} file(s) with errors.\n"
    )
    for matrix in valid:
        output.write(f"  ok {matrix.id} (latest version {matrix.version})\n")
    for error in repository.errors:
        output.write(f"  error {format_error(error)}\n")
    return EXIT_INVALID if repository.errors else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
