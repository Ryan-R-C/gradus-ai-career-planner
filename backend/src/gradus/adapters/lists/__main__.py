"""Validates the hand-maintained lists of `data/` (RN-607, step 2; task 07.18).

    uv run python -m gradus.adapters.lists [allowed_domains.yaml]

Exits with 0 when the list is valid and 1 otherwise, with one line per problem on stderr. Task
07.9 adds `data/forbidden_terms.yaml` to this same command.
"""

import sys
from collections.abc import Sequence
from pathlib import Path

from gradus.adapters.lists.allowed_domains import DEFAULT_FILE, read_allowed_domains


def main(argv: Sequence[str]) -> int:
    """RN-607, step 2: validates the allowed domains list; returns the exit code."""
    path = Path(argv[0]) if argv else DEFAULT_FILE
    result = read_allowed_domains(path)
    if result.allowed is None:
        for error in result.errors:
            print(error.describe(), file=sys.stderr)  # noqa: T201
        return 1
    count = len(result.allowed.domains)
    print(f"{path.name}: valid, version {result.allowed.version}, {count} domains")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
