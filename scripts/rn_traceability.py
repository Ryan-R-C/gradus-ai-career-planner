#!/usr/bin/env python3
"""Traceability of the business rules (RN-xxx).

Reads the IDs from docs/business-rules.md (the source of the rules) and checks where each one appears.

    python3 scripts/rn_traceability.py           # plan: is every rule in some stage?
    python3 scripts/rn_traceability.py --code    # code: which rules already have a test and an implementation?

In plan mode, it exits with code 1 if some rule is not in any stage file. The stage files are
docs/plano/etapa-*.md today (in Portuguese); stage-*.md files, in docs/plano/ or in docs/plan/
(where the follow-up translation moves them), are read too. In code mode, it only reports (the
code grows stage by stage).
"""

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECIFICATION = ROOT / "docs" / "business-rules.md"
PLAN_FOLDERS = (ROOT / "docs" / "plano", ROOT / "docs" / "plan")
STAGE_PATTERNS = ("etapa-*.md", "stage-*.md")
SOURCES = ROOT / "backend" / "src"
TESTS = ROOT / "backend" / "tests"

DEFINITION = re.compile(r"^\*\*(RN-\d{3})\b", re.MULTILINE)
MENTION = re.compile(r"\bRN-(\d{3})\b")
TEST = re.compile(r"\btest_rn(\d{3})_")


def specification_rules() -> list[str]:
    return DEFINITION.findall(SPECIFICATION.read_text(encoding="utf-8"))


def mentions(files: list[Path], pattern: re.Pattern[str]) -> dict[str, set[str]]:
    where: dict[str, set[str]] = defaultdict(set)
    for file in files:
        for number in pattern.findall(file.read_text(encoding="utf-8")):
            where[f"RN-{number}"].add(file.relative_to(ROOT).as_posix())
    return where


def plan_mode(rules: list[str]) -> int:
    stages = sorted(
        {
            stage
            for folder in PLAN_FOLDERS
            for pattern in STAGE_PATTERNS
            for stage in folder.glob(pattern)
        }
    )
    if not stages:
        print("No stage file (docs/plano/etapa-*.md or stage-*.md) found. Run /plan.")
        return 1
    where = mentions(stages, MENTION)
    missing = [rn for rn in rules if rn not in where]
    unknown = sorted(set(where) - set(rules))
    print(f"{len(rules) - len(missing)} of {len(rules)} rules appear in the plan.")
    if missing:
        print("Rules without a stage:", ", ".join(missing))
    if unknown:
        print("IDs cited in the plan that do not exist in the specification:", ", ".join(unknown))
    return 1 if missing or unknown else 0


def code_mode(rules: list[str]) -> int:
    implemented = mentions(sorted(SOURCES.rglob("*.py")), MENTION) if SOURCES.exists() else {}
    tested = mentions(sorted(TESTS.rglob("test_*.py")), TEST) if TESTS.exists() else {}
    print("| RN | Test | Implementation |")
    print("| --- | --- | --- |")
    for rn in rules:
        test = "yes" if rn in tested else "-"
        implementation = "yes" if rn in implemented else "-"
        print(f"| {rn} | {test} | {implementation} |")
    total = sum(1 for rn in rules if rn in tested and rn in implemented)
    print(f"\n{total} of {len(rules)} rules with a test and an implementation.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--code", action="store_true", help="coverage report for the code")
    args = parser.parse_args()
    rules = specification_rules()
    if not rules:
        print(f"No rule found in {SPECIFICATION}", file=sys.stderr)
        return 1
    return code_mode(rules) if args.code else plan_mode(rules)


if __name__ == "__main__":
    sys.exit(main())
