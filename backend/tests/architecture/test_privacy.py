"""Privacy architecture guards (task 04.2; RN-205, RN-208, RN-803, RN-804).

Static (AST) checks over the source folders that handle the resume and the anonymizer:

- RN-208: reading, anonymization, language detection and the use cases write nothing to disk.
- RN-804: reading, anonymization and language detection neither log nor print.
- RN-205: `AnonymizedText` is only built in `adapters/anonymization` (no call, alias, subclass,
  cast, `dataclasses.replace`/`copy.replace` or `object.__setattr__` outside it).
- RN-803: the anonymizer's context and result stay out of `adapters/llm` and
  `adapters/persistence`.

A folder that does not exist yet has no files and passes; the guards protect the tasks that
create it. Every checker is proven on small synthetic snippets: each forbidden pattern must be
flagged and each allowed one must not.

An AST guard sees names, not types or runtime values, so it is conservative where it cannot
decide (a non-literal file mode is a violation) and cannot see everything (a write through a file
object received from elsewhere, or `getattr(os, "write")`); the runtime tests of the reading and
anonymization tasks cover the rest.
"""

import ast
import re
import sys
import textwrap
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2] / "src" / "gradus"

DISK_FREE_FOLDERS = (
    "adapters/reading",
    "adapters/anonymization",
    "adapters/language",
    "use_cases",
)
"""RN-208: folders that touch the resume and must not write anything to disk."""

LOG_FREE_FOLDERS = ("adapters/reading", "adapters/anonymization", "adapters/language")
"""RN-804: folders that handle the resume's text and must not log or print."""

ANONYMIZER_FOLDER = "adapters/anonymization"
"""RN-205: the only folder that builds an `AnonymizedText`."""

ANONYMIZED_TEXT_DEFINITION = "ports/anonymizer.py"
"""The module that defines `AnonymizedText` (task 04.1)."""

CONTEXT_FREE_FOLDERS = ("adapters/llm", "adapters/persistence")
"""RN-803: folders that never see the anonymizer's context (marker map, name parts, links)."""

Violation = tuple[int, str]
Checker = Callable[[ast.Module], list[Violation]]


# ---------------------------------------------------------------- shared helpers


def _python_files(folders: Iterable[str]) -> list[Path]:
    """The `.py` files under each folder; a folder that does not exist yet has none."""
    files: list[Path] = []
    for folder in folders:
        directory = ROOT / folder
        if directory.is_dir():
            files.extend(sorted(directory.rglob("*.py")))
    return files


def _all_source_files() -> list[Path]:
    return sorted(ROOT.rglob("*.py"))


def _is_under(file: Path, folder: str) -> bool:
    return (ROOT / folder) in file.parents


def _parse(file: Path) -> ast.Module:
    return ast.parse(file.read_text(encoding="utf-8"), filename=str(file))


def _report(files: Iterable[Path], checker: Checker) -> list[str]:
    return [
        f"{file.relative_to(ROOT)}:{line}: {message}"
        for file in files
        for line, message in checker(_parse(file))
    ]


class _Names:
    """Resolves names to the dotted path they were imported as (`p.dump` -> `pickle.dump`)."""

    def __init__(self, tree: ast.Module) -> None:
        self.aliases: dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname:
                        self.aliases[alias.asname] = alias.name
                    else:
                        top = alias.name.split(".")[0]
                        self.aliases[top] = top
            elif isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    if alias.name != "*":
                        self.aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"

    def qualified(self, node: ast.expr) -> str | None:
        """`os.write` for `os.write`, `pickle.dump` for `p.dump` after `import pickle as p`; the
        bare name for a builtin; None when the base is not a name (e.g. `Path(x).write_text`)."""
        if isinstance(node, ast.Name):
            return self.aliases.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            base = self.qualified(node.value)
            return f"{base}.{node.attr}" if base else None
        return None


def _imported_modules(tree: ast.Module) -> Iterator[tuple[int, str]]:
    """Each absolute module an `import` or `from ... import` statement brings in."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            yield node.lineno, node.module


def _top(module: str) -> str:
    return module.split(".")[0]


DYNAMIC_CODE = {"__import__", "importlib.import_module", "importlib.__import__", "exec", "eval"}


def _dynamic_code(tree: ast.Module, names: _Names) -> list[Violation]:
    """Dynamic imports and `exec`/`eval` would hide any forbidden module from the AST."""
    return [
        (node.lineno, f"{names.qualified(node.func)}() hides what is imported or run")
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and names.qualified(node.func) in DYNAMIC_CODE
    ]


# ---------------------------------------------------------------- RN-208: no disk writes

DISK_MODULES = {"tempfile", "shutil", "shelve", "dbm", "sqlite3"}

DISK_CALLS = {
    "pickle.dump",
    "pickle.dumps",
    "pickle.Pickler",
    "marshal.dump",
    "marshal.dumps",
    "os.write",
    "os.pwrite",
    "os.writev",
    "os.pwritev",
    "os.makedirs",
    "os.mkdir",
    "os.rename",
    "os.renames",
    "os.replace",
    "os.link",
    "os.symlink",
    "os.truncate",
    "os.ftruncate",
    "os.mkfifo",
    "os.mknod",
    "os.sendfile",
    "os.copy_file_range",
}

DISK_METHODS = {"write_text", "write_bytes", "touch", "mkdir", "symlink_to", "hardlink_to"}
"""`pathlib.Path` methods that create or write files, whatever the receiver is called."""

OPEN_WITH_MODE_SECOND = {
    "open",
    "builtins.open",
    "io.open",
    "io.FileIO",
    "codecs.open",
    "os.fdopen",
    "gzip.open",
    "gzip.GzipFile",
    "bz2.open",
    "bz2.BZ2File",
    "lzma.open",
    "lzma.LZMAFile",
    "tarfile.open",
    "tarfile.TarFile",
    "zipfile.ZipFile",
}
"""Functions that open a file and take the mode as the second positional argument."""

READ_ONLY_OS_FLAGS = {"os.O_RDONLY"}
MODE_LIKE = re.compile(r"^[rwxabtU+]{1,4}$")
WRITE_MODE_CHARACTERS = set("wxa+")


def _literal_mode_problem(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        if set(node.value) & WRITE_MODE_CHARACTERS:
            return f"opens a file in write mode {node.value!r}"
        if not MODE_LIKE.match(node.value):
            return f"opens a file with an unrecognized mode {node.value!r}"
        return None
    return "opens a file with a non-literal mode, which cannot be proven read-only"


def _unpacked(call: ast.Call) -> bool:
    return any(isinstance(arg, ast.Starred) for arg in call.args) or any(
        keyword.arg is None for keyword in call.keywords
    )


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((kw.value for kw in call.keywords if kw.arg == name), None)


def _open_problem(call: ast.Call, qualified: str | None) -> str | None:
    """The mode of a call that opens a file; None when it opens for reading only."""
    if _unpacked(call):
        return "opens a file with * or ** arguments, so the mode cannot be checked"
    mode = _keyword(call, "mode")
    if mode is not None:
        return _literal_mode_problem(mode)
    if qualified in OPEN_WITH_MODE_SECOND:
        return _literal_mode_problem(call.args[1]) if len(call.args) > 1 else None
    # A method `.open` on some object (Path.open(mode), ZipFile.open(name, mode)): the mode may
    # be the first or the second positional argument. A literal that is not mode-like is a
    # member name; anything else must be a literal read mode (or pass the mode by keyword).
    for arg in call.args[:2]:
        member_name = isinstance(arg, ast.Constant) and isinstance(arg.value, str)
        if member_name and not MODE_LIKE.match(ast.literal_eval(arg)):
            continue
        problem = _literal_mode_problem(arg)
        if problem:
            return f"{problem} (pass mode='r' or 'rb' by keyword)"
    return None


def _os_open_problem(call: ast.Call, names: _Names) -> str | None:
    if _unpacked(call):
        return "os.open with * or ** arguments, so the flags cannot be checked"
    flags = _keyword(call, "flags")
    if flags is None and len(call.args) > 1:
        flags = call.args[1]
    if flags is None or names.qualified(flags) not in READ_ONLY_OS_FLAGS:
        return "os.open with flags other than os.O_RDONLY may write to disk"
    return None


def find_disk_writes(tree: ast.Module) -> list[Violation]:
    """RN-208: every way the module could write a file, as (line, reason)."""
    names = _Names(tree)
    violations: list[Violation] = [
        (line, f"imports {module}, which writes to disk")
        for line, module in _imported_modules(tree)
        if _top(module) in DISK_MODULES
    ]
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in {"pickle", "marshal", "os"}:
            violations.extend(
                (node.lineno, f"imports {node.module}.{alias.name}, which writes to disk")
                for alias in node.names
                if f"{node.module}.{alias.name}" in DISK_CALLS
            )
        if not isinstance(node, ast.Call):
            continue
        qualified = names.qualified(node.func)
        if qualified in DISK_CALLS:
            violations.append((node.lineno, f"calls {qualified}, which writes to disk"))
        elif qualified == "os.open":
            problem = _os_open_problem(node, names)
            if problem:
                violations.append((node.lineno, problem))
        elif qualified in OPEN_WITH_MODE_SECOND or (
            isinstance(node.func, ast.Attribute) and node.func.attr == "open"
        ):
            problem = _open_problem(node, qualified)
            if problem:
                violations.append((node.lineno, problem))
        elif isinstance(node.func, ast.Attribute) and node.func.attr in DISK_METHODS:
            violations.append((node.lineno, f"calls .{node.func.attr}(), which writes to disk"))
    violations.extend(_dynamic_code(tree, names))
    return sorted(violations)


# ---------------------------------------------------------------- RN-804: no logging or print

LOG_MODULES = {"logging", "loguru", "structlog", "warnings", "traceback", "pprint", "faulthandler"}
PRINT = {"print", "builtins.print"}
STANDARD_STREAMS = {"sys.stdout", "sys.stderr", "sys.__stdout__", "sys.__stderr__"}


def find_logging_or_print(tree: ast.Module) -> list[Violation]:
    """RN-804: logging, warnings, tracebacks, `print` and the standard streams, as
    (line, reason)."""
    names = _Names(tree)
    violations: list[Violation] = [
        (line, f"imports {module}, which writes text to a log or the console")
        for line, module in _imported_modules(tree)
        if _top(module) in LOG_MODULES
    ]
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "sys":
            violations.extend(
                (node.lineno, f"imports sys.{alias.name}, a console stream")
                for alias in node.names
                if f"sys.{alias.name}" in STANDARD_STREAMS
            )
        elif isinstance(node, ast.Name | ast.Attribute) and isinstance(node.ctx, ast.Load):
            qualified = names.qualified(node)
            if qualified in PRINT:
                violations.append((node.lineno, "uses print(), which writes to the console"))
            elif qualified in STANDARD_STREAMS:
                violations.append((node.lineno, f"uses {qualified}, a console stream"))
    violations.extend(_dynamic_code(tree, names))
    return sorted(violations)


# ---------------------------------------------------------------- RN-205: AnonymizedText

ANONYMIZED_TEXT = "AnonymizedText"
REPLACE_CALLS = {"dataclasses.replace", "copy.replace"}
TYPE_CHECKS = {"isinstance", "issubclass"}
STRING_LOOKUPS = {"getattr", "cast", "typing.cast", "setattr", "delattr"}


def _subtree_ids(node: ast.AST | None) -> set[int]:
    return {id(child) for child in ast.walk(node)} if node is not None else set()


def _annotation_ids(tree: ast.Module) -> set[int]:
    """The nodes inside type annotations, where naming a type builds nothing."""
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            arguments = node.args
            every = [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
            every += [arg for arg in (arguments.vararg, arguments.kwarg) if arg]
            for argument in every:
                ids |= _subtree_ids(argument.annotation)
            ids |= _subtree_ids(node.returns)
        elif isinstance(node, ast.AnnAssign):
            ids |= _subtree_ids(node.annotation)
    return ids


def _harmless_reference_ids(tree: ast.Module, names: _Names) -> set[int]:
    """Annotations, the type of `isinstance`/`issubclass` and class patterns of `match`."""
    ids = _annotation_ids(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if names.qualified(node.func) in TYPE_CHECKS and len(node.args) == 2:
                ids |= _subtree_ids(node.args[1])
        elif isinstance(node, ast.MatchClass):
            ids |= _subtree_ids(node.cls)
    return ids


def _string_lookup(call: ast.Call, names: _Names, identifiers: Iterable[str]) -> str | None:
    """A `getattr(module, "AnonymizedText")` or `cast("AnonymizedText", ...)` style reference."""
    if names.qualified(call.func) not in STRING_LOOKUPS:
        return None
    for arg in call.args:
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            for identifier in identifiers:
                if re.search(rf"\b{identifier}\b", arg.value):
                    return identifier
    return None


def _is_star_import_of_anonymizer(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.ImportFrom)
        and (node.module or "").split(".")[-1] == "anonymizer"
        and any(alias.name == "*" for alias in node.names)
    )


def find_anonymized_text_construction(
    tree: ast.Module, *, defines_it: bool = False
) -> list[Violation]:
    """RN-205: any use of `AnonymizedText` that could build one, as (line, reason).

    Allowed: naming it in an annotation, in `isinstance`/`issubclass` and in a `match` class
    pattern, and importing it under its own name. Anything else (a call, an alias, a subclass,
    `cast`, `functools.partial`, `getattr` by name, a star import, a class of the same name
    outside its definition module) is only for `adapters/anonymization`.
    """
    names = _Names(tree)
    harmless = _harmless_reference_ids(tree, names)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            violations.extend(
                (node.lineno, f"imports AnonymizedText as {alias.asname}, which hides its use")
                for alias in node.names
                if alias.name == ANONYMIZED_TEXT and alias.asname
            )
            if _is_star_import_of_anonymizer(node):
                violations.append((node.lineno, "star import from the anonymizer port"))
        elif isinstance(node, ast.ClassDef) and node.name == ANONYMIZED_TEXT and not defines_it:
            violations.append((node.lineno, "defines another class named AnonymizedText"))
        elif isinstance(node, ast.Name) and node.id == ANONYMIZED_TEXT:
            if id(node) not in harmless:
                violations.append((node.lineno, "builds, aliases or rebinds AnonymizedText"))
        elif isinstance(node, ast.Attribute) and node.attr == ANONYMIZED_TEXT:
            if id(node) not in harmless:
                violations.append((node.lineno, "builds or aliases AnonymizedText"))
        elif isinstance(node, ast.Call) and _string_lookup(node, names, [ANONYMIZED_TEXT]):
            violations.append((node.lineno, "reaches AnonymizedText by its name in a string"))
    return sorted(violations)


def _parents(tree: ast.Module) -> dict[int, ast.AST]:
    return {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}


def _is_frozen_init_idiom(attribute: ast.Attribute, parents: dict[int, ast.AST]) -> bool:
    """`object.__setattr__(self, ...)` in a method, the frozen dataclass `__post_init__` idiom:
    it only sets attributes of an instance of the method's own class."""
    call = parents.get(id(attribute))
    if not isinstance(call, ast.Call) or call.func is not attribute or not call.args:
        return False
    if not (isinstance(attribute.value, ast.Name) and attribute.value.id == "object"):
        return False
    target = call.args[0]
    node: ast.AST | None = call
    while node is not None and not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        node = parents.get(id(node))
    if node is None or not isinstance(parents.get(id(node)), ast.ClassDef):
        return False
    parameters = [*node.args.posonlyargs, *node.args.args]
    return bool(parameters) and isinstance(target, ast.Name) and target.id == parameters[0].arg


def find_anonymized_text_mutation(tree: ast.Module) -> list[Violation]:
    """RN-205: copies with changes and writes that bypass the frozen `AnonymizedText`, as
    (line, reason).

    Without types the AST cannot tell whether the object is an `AnonymizedText`, so outside the
    domain (which cannot import the port) and `adapters/anonymization` every
    `dataclasses.replace`, `copy.replace`, `__replace__` and `__setattr__` is a violation, except
    `object.__setattr__(self, ...)` in a method of the object's own class.
    """
    names = _Names(tree)
    parents = _parents(tree)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in {"dataclasses", "copy"}:
            violations.extend(
                (node.lineno, f"imports {node.module}.replace, which can forge an AnonymizedText")
                for alias in node.names
                if alias.name == "replace"
            )
        elif isinstance(node, ast.Attribute):
            if node.attr == "__replace__":
                violations.append((node.lineno, "uses __replace__, which can forge AnonymizedText"))
            elif node.attr == "__setattr__" and not _is_frozen_init_idiom(node, parents):
                violations.append(
                    (node.lineno, "uses __setattr__ outside the frozen init idiom on self")
                )
            elif names.qualified(node) in REPLACE_CALLS:
                violations.append((node.lineno, f"uses {names.qualified(node)}"))
    return sorted(violations)


# ---------------------------------------------------------------- RN-803: context and result

CONTEXT_TYPES = ("AnonymizationContext", "AnonymizationResult")
ANONYMIZER_MODULE = "gradus.ports.anonymizer"


def find_context_or_result(tree: ast.Module) -> list[Violation]:
    """RN-803: any reference to the anonymizer's context or result, as (line, reason).

    Importing the whole anonymizer port module is also a violation: through it, the context and
    the result are reachable without naming them in an import.
    """
    names = _Names(tree)
    annotations = _annotation_ids(tree)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            violations.extend(
                (node.lineno, "imports the whole anonymizer port module")
                for alias in node.names
                if alias.name == ANONYMIZER_MODULE
            )
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in CONTEXT_TYPES:
                    violations.append((node.lineno, f"imports {alias.name}"))
                elif node.module == "gradus.ports" and alias.name == "anonymizer":
                    violations.append((node.lineno, "imports the whole anonymizer port module"))
            if _is_star_import_of_anonymizer(node):
                violations.append((node.lineno, "star import from the anonymizer port"))
        elif isinstance(node, ast.Name) and node.id in CONTEXT_TYPES:
            violations.append((node.lineno, f"uses {node.id}"))
        elif isinstance(node, ast.Attribute) and node.attr in CONTEXT_TYPES:
            violations.append((node.lineno, f"uses {node.attr}"))
        elif isinstance(node, ast.Call) and (found := _string_lookup(node, names, CONTEXT_TYPES)):
            violations.append((node.lineno, f"reaches {found} by its name in a string"))
        elif (
            id(node) in annotations
            and isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and any(re.search(rf"\b{name}\b", node.value) for name in CONTEXT_TYPES)
        ):
            violations.append((node.lineno, "names the context or result in an annotation"))
    return sorted(violations)


# ---------------------------------------------------------------- scopes


def _anonymized_text_scope() -> list[Path]:
    """Every source file except the anonymizer adapter, which builds `AnonymizedText`."""
    return [file for file in _all_source_files() if not _is_under(file, ANONYMIZER_FOLDER)]


def _mutation_scope() -> list[Path]:
    """Outside the domain (it cannot import the port; import-linter) and the anonymizer."""
    return [file for file in _anonymized_text_scope() if not _is_under(file, "domain")]


def test_rn208_scanned_folders_live_under_the_package() -> None:
    """The folder names are paths under `src/gradus`; a typo would make a guard vacuous."""
    for folder in {*DISK_FREE_FOLDERS, *LOG_FREE_FOLDERS, ANONYMIZER_FOLDER, *CONTEXT_FREE_FOLDERS}:
        assert (ROOT / folder).parent.is_dir(), f"{folder}: parent folder does not exist"
    assert (ROOT / "use_cases").is_dir()
    assert (ROOT / ANONYMIZED_TEXT_DEFINITION).is_file()


def test_rn205_scopes_cover_the_anonymizer_port_and_the_use_cases() -> None:
    scope = _anonymized_text_scope()
    assert ROOT / ANONYMIZED_TEXT_DEFINITION in scope
    assert ROOT / ANONYMIZED_TEXT_DEFINITION in _mutation_scope()
    assert any(_is_under(file, "use_cases") for file in _mutation_scope())
    assert not any(_is_under(file, "domain") for file in _mutation_scope())


# ---------------------------------------------------------------- the guards over the code


def test_rn208_reading_anonymization_and_use_cases_do_not_write_to_disk() -> None:
    violations = _report(_python_files(DISK_FREE_FOLDERS), find_disk_writes)
    assert not violations, "RN-208: the resume stays in memory:\n" + "\n".join(violations)


def test_rn804_reading_and_anonymization_do_not_use_logging_or_print() -> None:
    violations = _report(_python_files(LOG_FREE_FOLDERS), find_logging_or_print)
    assert not violations, "RN-804: no text in logs or console:\n" + "\n".join(violations)


def test_rn205_anonymized_text_is_only_built_in_the_anonymizer() -> None:
    violations = [
        f"{file.relative_to(ROOT)}:{line}: {message}"
        for file in _anonymized_text_scope()
        for line, message in find_anonymized_text_construction(
            _parse(file), defines_it=file == ROOT / ANONYMIZED_TEXT_DEFINITION
        )
    ]
    violations += _report(_mutation_scope(), find_anonymized_text_mutation)
    assert not violations, (
        "RN-205: only adapters/anonymization builds an AnonymizedText:\n" + "\n".join(violations)
    )


def test_rn803_context_and_result_stay_out_of_llm_and_persistence() -> None:
    violations = _report(_python_files(CONTEXT_FREE_FOLDERS), find_context_or_result)
    assert not violations, "RN-803: the marker map stays in memory:\n" + "\n".join(violations)


# ---------------------------------------------------------------- the checkers, on snippets


def _check(checker: Checker, source: str) -> list[Violation]:
    return checker(ast.parse(textwrap.dedent(source)))


DISK_WRITES = {
    "open_write": "open(path, 'w')",
    "open_append": "open(path, 'a')",
    "open_exclusive": "open(path, 'xb')",
    "open_update": "open(path, 'r+')",
    "open_mode_keyword": "open(path, mode='wb')",
    "open_mode_variable": "open(path, mode)",
    "open_mode_keyword_variable": "open(path, mode=chosen)",
    "open_unpacked_kwargs": "open(path, **options)",
    "open_unpacked_args": "open(*arguments)",
    "io_open_write": "import io\nio.open(path, 'w')",
    "open_imported_from_io": "from io import open as o\no(path, 'w')",
    "gzip_open_write": "import gzip\ngzip.open(path, 'wb')",
    "os_fdopen_write": "import os\nos.fdopen(fd, 'w')",
    "zipfile_write": "import zipfile\nzipfile.ZipFile(path, 'w')",
    "path_open_write": "Path(path).open('w')",
    "path_open_mode_keyword": "Path(path).open(mode='a')",
    "path_open_mode_variable": "path.open(mode)",
    "zip_member_open_write": "archive.open('word/document.xml', 'w')",
    "os_open_write_flags": "import os\nos.open(path, os.O_WRONLY | os.O_CREAT)",
    "os_open_flags_variable": "import os\nos.open(path, flags)",
    "os_write": "import os\nos.write(fd, data)",
    "os_write_imported": "from os import write\nwrite(fd, data)",
    "os_makedirs": "import os\nos.makedirs(path)",
    "os_replace": "import os\nos.replace(a, b)",
    "write_text": "Path(path).write_text(text)",
    "write_bytes": "path.write_bytes(data)",
    "touch": "path.touch()",
    "tempfile": "import tempfile",
    "tempfile_from": "from tempfile import NamedTemporaryFile",
    "shutil": "import shutil",
    "shutil_alias": "import shutil as sh",
    "shelve": "import shelve",
    "sqlite3": "import sqlite3",
    "pickle_dump": "import pickle\npickle.dump(value, stream)",
    "pickle_dumps": "import pickle\npickle.dumps(value)",
    "pickle_alias": "import pickle as p\np.dump(value, stream)",
    "pickle_from_import": "from pickle import dumps",
    "marshal_dump": "import marshal\nmarshal.dump(value, stream)",
    "dynamic_import": "__import__('tempfile')",
    "importlib": "import importlib\nimportlib.import_module(name)",
    "exec": "exec(code)",
}

DISK_ALLOWED = {
    "open_read_default": "open(path)",
    "open_read_binary": "open(path, 'rb')",
    "open_read_keyword": "open(path, mode='r', encoding='utf-8')",
    "path_open_default": "Path(path).open()",
    "path_open_read": "Path(path).open('rb')",
    "zip_member_open_default_by_keyword": "archive.open(name, mode='r')",
    "zip_member_open_literal_name": "archive.open('word/document.xml')",
    "os_open_read_only": "import os\nos.open(path, os.O_RDONLY)",
    "bytes_io": "import io\nbuffer = io.BytesIO(data)\nbuffer.write(more)",
    "pickle_loads": "import pickle\npickle.loads(blob)",
    "str_replace": "text.replace('a', 'b')",
    "re_compile": "import re\nre.compile(pattern)",
    "read_text": "Path(path).read_text()",
}


@pytest.mark.parametrize("source", DISK_WRITES.values(), ids=DISK_WRITES.keys())
def test_rn208_checker_flags_each_disk_write(source: str) -> None:
    assert _check(find_disk_writes, source)


@pytest.mark.parametrize("source", DISK_ALLOWED.values(), ids=DISK_ALLOWED.keys())
def test_rn208_checker_allows_reading_in_memory(source: str) -> None:
    assert _check(find_disk_writes, source) == []


LOGGING = {
    "logging": "import logging",
    "logging_from": "from logging import getLogger",
    "logging_submodule": "import logging.handlers",
    "loguru": "from loguru import logger",
    "structlog": "import structlog",
    "warnings": "import warnings\nwarnings.warn(text)",
    "traceback": "import traceback\ntraceback.print_exc()",
    "pprint": "from pprint import pprint",
    "print": "print(text)",
    "print_alias": "show = print",
    "builtins_print": "import builtins\nbuiltins.print(text)",
    "stdout": "import sys\nsys.stdout.write(text)",
    "stderr": "import sys\nprint_to = sys.stderr",
    "stdout_from": "from sys import stdout",
    "dynamic_import": "__import__('logging')",
}

LOGGING_ALLOWED = {
    "sys_version": "import sys\nsys.version_info",
    "method_named_print": "report.print_summary()",
    "string_mentioning_print": "label = 'print'",
    "counter": "from collections import Counter\nCounter(types)",
}


@pytest.mark.parametrize("source", LOGGING.values(), ids=LOGGING.keys())
def test_rn804_checker_flags_each_logging_or_print(source: str) -> None:
    assert _check(find_logging_or_print, source)


@pytest.mark.parametrize("source", LOGGING_ALLOWED.values(), ids=LOGGING_ALLOWED.keys())
def test_rn804_checker_allows_code_without_output(source: str) -> None:
    assert _check(find_logging_or_print, source) == []


CONSTRUCTION = {
    "call": "from gradus.ports.anonymizer import AnonymizedText\nAnonymizedText(raw)",
    "module_attribute_call": "from gradus.ports import anonymizer\nanonymizer.AnonymizedText(raw)",
    "alias_import": "from gradus.ports.anonymizer import AnonymizedText as Safe",
    "relative_alias_import": "from ..ports.anonymizer import AnonymizedText as Safe",
    "assigned_alias": "from gradus.ports.anonymizer import AnonymizedText\nSafe = AnonymizedText",
    "partial": "import functools\nfunctools.partial(AnonymizedText)",
    "map": "list(map(AnonymizedText, texts))",
    "dunder_new": "AnonymizedText.__new__(AnonymizedText)",
    "object_new": "object.__new__(AnonymizedText)",
    "subclass": "class Fake(AnonymizedText):\n    pass",
    "cast": "from typing import cast\ncast(AnonymizedText, raw)",
    "cast_string": "from typing import cast\ncast('AnonymizedText', raw)",
    "getattr_by_name": "getattr(anonymizer, 'AnonymizedText')(raw)",
    "rebinding": "AnonymizedText = str",
    "shadow_class": "class AnonymizedText:\n    text: str",
    "star_import": "from gradus.ports.anonymizer import *",
}

CONSTRUCTION_ALLOWED = {
    "import": "from gradus.ports.anonymizer import AnonymizedText",
    "parameter_annotation": "def send(text: AnonymizedText) -> None: ...",
    "return_annotation": "def last() -> AnonymizedText | None: ...",
    "nested_annotation": "def send(texts: list[AnonymizedText], *more: AnonymizedText): ...",
    "field_annotation": "class Request:\n    text: AnonymizedText",
    "string_annotation": "def send(text: 'AnonymizedText') -> None: ...",
    "isinstance": "isinstance(value, AnonymizedText)",
    "isinstance_tuple": "isinstance(value, (AnonymizedText, str))",
    "match_pattern": "match value:\n    case AnonymizedText(text=t):\n        pass",
    "attribute_read": "result.text.text",
    "docstring": '"""Only an AnonymizedText(...) reaches the LLM."""',
}


@pytest.mark.parametrize("source", CONSTRUCTION.values(), ids=CONSTRUCTION.keys())
def test_rn205_checker_flags_each_construction_outside_the_anonymizer(source: str) -> None:
    assert _check(find_anonymized_text_construction, source)


@pytest.mark.parametrize("source", CONSTRUCTION_ALLOWED.values(), ids=CONSTRUCTION_ALLOWED.keys())
def test_rn205_checker_allows_annotations_and_type_checks(source: str) -> None:
    assert _check(find_anonymized_text_construction, source) == []


def test_rn205_checker_allows_the_class_in_its_definition_module() -> None:
    tree = ast.parse("class AnonymizedText:\n    text: str")
    assert find_anonymized_text_construction(tree, defines_it=True) == []


MUTATION = {
    "dataclasses_replace": "import dataclasses\ndataclasses.replace(text, text=raw)",
    "dataclasses_replace_alias": "import dataclasses as dc\ndc.replace(text, text=raw)",
    "replace_imported": "from dataclasses import replace\nreplace(text, text=raw)",
    "replace_imported_alias": "from dataclasses import replace as r\nr(text, text=raw)",
    "copy_replace": "import copy\ncopy.replace(text, text=raw)",
    "copy_replace_imported": "from copy import replace",
    "dunder_replace": "text.__replace__(text=raw)",
    "object_setattr_on_other": "object.__setattr__(result.text, 'text', raw)",
    "object_setattr_module_level": "object.__setattr__(text, 'text', raw)",
    "object_setattr_on_parameter": (
        "class Use:\n    def run(self, text):\n        object.__setattr__(text, 'text', raw)"
    ),
    "object_setattr_in_function": "def forge(self):\n    object.__setattr__(self, 'text', raw)",
    "object_setattr_reference": "setter = object.__setattr__",
    "type_setattr": "type(text).__setattr__(text, 'text', raw)",
    "super_setattr": "class Use:\n    def run(self):\n        super().__setattr__('text', raw)",
}

MUTATION_ALLOWED = {
    "frozen_init_idiom": (
        "class Result:\n"
        "    def __post_init__(self):\n"
        "        object.__setattr__(self, 'counts', dict(self.counts))"
    ),
    "frozen_init_idiom_other_name": (
        "class Result:\n    def __post_init__(this):\n        object.__setattr__(this, 'a', 1)"
    ),
    "str_replace": "text.replace('a', 'b')",
    "setattr_builtin": "setattr(options, 'flag', True)",
    "copy_copy": "import copy\ncopy.copy(value)",
}


@pytest.mark.parametrize("source", MUTATION.values(), ids=MUTATION.keys())
def test_rn205_checker_flags_each_replace_or_setattr(source: str) -> None:
    assert _check(find_anonymized_text_mutation, source)


@pytest.mark.parametrize("source", MUTATION_ALLOWED.values(), ids=MUTATION_ALLOWED.keys())
def test_rn205_checker_allows_the_frozen_init_idiom(source: str) -> None:
    assert _check(find_anonymized_text_mutation, source) == []


CONTEXT_USES = {
    "import_context": "from gradus.ports.anonymizer import AnonymizationContext",
    "import_result": "from gradus.ports.anonymizer import AnonymizationResult",
    "import_context_alias": "from gradus.ports.anonymizer import AnonymizationContext as C",
    "relative_import": "from ..ports.anonymizer import AnonymizationResult",
    "module_import": "import gradus.ports.anonymizer",
    "module_import_alias": "import gradus.ports.anonymizer as a",
    "module_from_import": "from gradus.ports import anonymizer",
    "attribute": "x = anonymizer.AnonymizationContext",
    "annotation": "def save(context: AnonymizationContext) -> None: ...",
    "string_annotation": "def save(result: 'AnonymizationResult') -> None: ...",
    "getattr_by_name": "getattr(module, 'AnonymizationContext')",
    "star_import": "from gradus.ports.anonymizer import *",
}

CONTEXT_ALLOWED = {
    "anonymized_text_import": "from gradus.ports.anonymizer import AnonymizedText",
    "anonymized_text_annotation": "def complete(text: AnonymizedText) -> str: ...",
    "failure_import": "from gradus.ports.anonymizer import AnonymizationFailure",
    "docstring": '"""Never receives the AnonymizationContext (RN-803)."""',
}


@pytest.mark.parametrize("source", CONTEXT_USES.values(), ids=CONTEXT_USES.keys())
def test_rn803_checker_flags_each_use_of_context_or_result(source: str) -> None:
    assert _check(find_context_or_result, source)


@pytest.mark.parametrize("source", CONTEXT_ALLOWED.values(), ids=CONTEXT_ALLOWED.keys())
def test_rn803_checker_allows_the_anonymized_text_alone(source: str) -> None:
    assert _check(find_context_or_result, source) == []


def test_rn208_guard_scans_nested_modules_and_skips_missing_folders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A module added deep in a scanned folder is checked; a folder not created yet has none."""
    nested = tmp_path / "adapters" / "reading" / "pdf"
    nested.mkdir(parents=True)
    (nested / "reader.py").write_text("open(path, 'w')\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path)
    files = _python_files(["adapters/reading", "adapters/not_created_yet"])
    assert files == [nested / "reader.py"]
    assert _report(files, find_disk_writes) == [
        "adapters/reading/pdf/reader.py:1: opens a file in write mode 'w'"
    ]
