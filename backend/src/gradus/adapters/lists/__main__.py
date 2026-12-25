"""Validates the hand-maintained lists of `data/` (RN-607, step 2; RN-808; tasks 07.18 and 07.9).

    uv run python -m gradus.adapters.lists [allowed_domains.yaml] [--forbidden-terms FILE]

Always checks both lists: the allowed domains (`data/allowed_domains.yaml`, or the positional
path) and the forbidden terms (`data/forbidden_terms.yaml`, or the `--forbidden-terms` path).
Exits with 0 when every list is valid and 1 otherwise, with one line per problem on stderr.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from gradus.adapters.lists import allowed_domains, forbidden_terms
from gradus.adapters.lists.files import ListFileError


def _report(errors: Sequence[ListFileError]) -> None:
    for error in errors:
        print(error.describe(), file=sys.stderr)  # noqa: T201


def _check_allowed_domains(path: Path) -> bool:
    """RN-607, step 2."""
    result = allowed_domains.read_allowed_domains(path)
    if result.allowed is None:
        _report(result.errors)
        return False
    count = len(result.allowed.domains)
    print(f"{path.name}: valid, version {result.allowed.version}, {count} domains")  # noqa: T201
    return True


def _check_forbidden_terms(path: Path) -> bool:
    """RN-808."""
    result = forbidden_terms.read_forbidden_terms(path)
    if result.terms is None:
        _report(result.errors)
        return False
    print(f"{path.name}: valid, version {result.terms.version}")  # noqa: T201
    return True


def main(argv: Sequence[str]) -> int:
    """RN-607, step 2, and RN-808: validates both lists; returns the exit code."""
    parser = argparse.ArgumentParser(prog="python -m gradus.adapters.lists")
    parser.add_argument(
        "allowed_domains",
        nargs="?",
        type=Path,
        default=allowed_domains.DEFAULT_FILE,
        help="allowed domains list (default: data/allowed_domains.yaml)",
    )
    parser.add_argument(
        "--forbidden-terms",
        type=Path,
        default=forbidden_terms.DEFAULT_FILE,
        help="forbidden terms list (default: data/forbidden_terms.yaml)",
    )
    arguments = parser.parse_args(list(argv))
    domains_valid = _check_allowed_domains(arguments.allowed_domains)
    terms_valid = _check_forbidden_terms(arguments.forbidden_terms)
    return 0 if domains_valid and terms_valid else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
