"""Privacy architecture guards (task 04.2; RN-204, RN-205, RN-208, RN-803, RN-804).

Static (AST) checks over the source folders that handle the resume and the anonymizer:

- RN-208: reading, anonymization, language detection, the use cases and, from task 05.2, the
  LLM adapter write nothing to disk and start no process.
- RN-804: reading, anonymization, language detection and, from task 05.2, the LLM adapter
  neither log nor print, directly or through a logging helper. In the LLM adapter, every
  `raise ClientError` inside an `except` block uses `from None`. `print` in the use cases (and
  anywhere else in `src`) is already refused by ruff's T20 rule, so this module does not repeat
  it; application logs with IDs only come in stage 8.
- RN-205: `AnonymizedText` is only built in `adapters/anonymization` (no call, alias, subclass,
  cast, pydantic model field, `dataclasses.replace`/`copy.replace` or `__setattr__` outside it).
- RN-204 (task 05.4): `Message` and `ClientRequest`, which accept any `str`, are built only in
  `adapters/llm/prompts.py` and `structured.py`, and `.complete` is called only in
  `structured.py` (or forwarded unchanged by a client wrapper's own `complete`), so every text
  that leaves the process went through `render`.
- RN-803: the anonymizer's context and result, and the `SessionMemory` that holds them (task
  04.13), stay out of `adapters/llm` and `adapters/persistence`; `adapters/persistence` never
  calls `dataclasses.asdict`/`astuple`, which would turn any of them into storable data.

A folder that does not exist yet has no files and passes; the guards protect the tasks that
create it, and a folder test keeps a typo from making a guard vacuous. Every checker is proven on
small synthetic snippets: each forbidden pattern must be flagged and each allowed one must not.

An AST guard sees names, not types or runtime values. It is conservative where it can decide
cheaply (a non-literal mode of the builtin `open` is a violation) and blind elsewhere: a write
through a file object received from elsewhere, `getattr(os, "write")`, `Path.open(mode)` with a
variable mode, a pydantic model reached through an intermediate base class, or a library that
logs internally. The runtime tests of the reading and anonymization tasks (no file created,
caplog at DEBUG without planted data) cover the rest.
"""

import ast
import re
import sys
import textwrap
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2] / "src" / "gradus"
REPOSITORY = ROOT.parents[2]
STAGE_4_PLAN = REPOSITORY / "docs" / "plan" / "stage-04-reading-and-anonymization.md"
STAGE_5_PLAN = REPOSITORY / "docs" / "plan" / "stage-05-llm-adapter.md"

DISK_FREE_FOLDERS = (
    "adapters/reading",
    "adapters/anonymization",
    "adapters/language",
    "use_cases",
)
"""RN-208: folders that touch the resume and must not write anything to disk."""

LLM_FOLDERS = ("adapters/llm",)
"""RN-208, RN-804 and RN-904 (task 05.2): the LLM adapter receives the anonymized resume and
keeps what it sends only in memory (the recorder), so it writes nothing to disk, neither logs nor
prints, and never chains a provider error that may quote the request into `ClientError`. A stage
5 deliverable, kept apart from the stage 4 folders above."""

LOG_FREE_FOLDERS = ("adapters/reading", "adapters/anonymization", "adapters/language")
"""RN-804: folders that handle the resume's text and must not log or print."""

ANONYMIZER_FOLDER = "adapters/anonymization"
"""RN-205: the only folder that builds an `AnonymizedText`."""

ANONYMIZED_TEXT_DEFINITION = "ports/anonymizer.py"
"""The module that defines `AnonymizedText` (task 04.1)."""

ALWAYS_MUTATION_CHECKED = ("adapters/llm", "use_cases")
"""RN-205: folders where every `replace`/`__setattr__` is checked, naming the type or not."""

CONTEXT_FREE_FOLDERS = ("adapters/llm", "adapters/persistence")
"""RN-803: folders that never see the anonymizer's context (marker map, name parts, links)."""

PERSISTENCE_FOLDERS = ("adapters/persistence",)
"""RN-803 (task 04.13, from the 04.2 review): folders that never call `dataclasses.asdict` or
`astuple`. The context and the session memory refuse pickling and `copy`, but `asdict` would
still read the fields of any dataclass that holds them (a stage 8 deliverable, task 08.1)."""

ADAPTERS_WITHOUT_RESUME_TEXT = frozenset({"lists", "matrices", "references", "texts", "web_search"})
"""Adapter folders that never receive the resume's text, so no privacy guard scans them. A new
adapter folder must be added here or to one of the scanned lists."""

Violation = tuple[int, str]
Checker = Callable[..., list[Violation]]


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


def _package_of(file: Path) -> str:
    """The package a module's relative imports start from (`gradus.use_cases` for
    `gradus/use_cases/x.py` and for `gradus/use_cases/__init__.py`)."""
    return ".".join(file.relative_to(ROOT.parent).with_suffix("").parts[:-1])


def _report(files: Iterable[Path], checker: Checker) -> list[str]:
    return [
        f"{file.relative_to(ROOT)}:{line}: {message}"
        for file in files
        for line, message in checker(_parse(file), package=_package_of(file))
    ]


def _absolute_module(node: ast.ImportFrom, package: str | None) -> str | None:
    """The absolute module of `from <module> import ...`, relative imports resolved."""
    if node.level == 0:
        return node.module
    if not package:
        return None
    parts = package.split(".")
    if node.level - 1 >= len(parts):
        return None
    base = parts[: len(parts) - (node.level - 1)]
    return ".".join([*base, node.module] if node.module else base)


class _Names:
    """Resolves names to the dotted path they were imported as (`p.dump` -> `pickle.dump`)."""

    def __init__(self, tree: ast.Module, package: str | None) -> None:
        self.aliases: dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname:
                        self.aliases[alias.asname] = alias.name
                    else:
                        top = alias.name.split(".")[0]
                        self.aliases[top] = top
            elif isinstance(node, ast.ImportFrom):
                module = _absolute_module(node, package)
                for alias in node.names:
                    if module and alias.name != "*":
                        self.aliases[alias.asname or alias.name] = f"{module}.{alias.name}"

    def qualified(self, node: ast.expr) -> str | None:
        """`os.write` for `os.write`, `pickle.dump` for `p.dump` after `import pickle as p`; the
        bare name for a builtin; None when the base is not a name (e.g. `Path(x).write_text`)."""
        if isinstance(node, ast.Name):
            return self.aliases.get(node.id, node.id)
        if isinstance(node, ast.Attribute):
            base = self.qualified(node.value)
            return f"{base}.{node.attr}" if base else None
        return None


def _imported_modules(tree: ast.Module, package: str | None) -> Iterator[tuple[int, str]]:
    """Each absolute module an `import` or `from ... import` statement brings in."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            module = _absolute_module(node, package)
            if module:
                yield node.lineno, module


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

DISK_MODULES = {"tempfile", "shutil", "shelve", "dbm", "sqlite3", "subprocess"}

_SPAWN = ["spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe"]
_EXEC = ["execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe"]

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
    "os.system",
    "os.popen",
    "os.posix_spawn",
    "os.posix_spawnp",
    *(f"os.{name}" for name in _SPAWN + _EXEC),
}
"""Functions that write files or start a process (which could write anything)."""

DISK_METHODS = {
    "write_text",
    "write_bytes",
    "touch",
    "mkdir",
    "symlink_to",
    "hardlink_to",
    "save",
    "rename",
}
"""Methods that create or write files (`pathlib.Path`, images, documents), whatever the receiver
is called."""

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
"""Known functions that open a file and take the mode as the second positional argument; their
mode must be a literal read mode."""

READ_ONLY_OS_FLAGS = {"os.O_RDONLY"}
MODE_LIKE = re.compile(r"^[rwxabtU+]{1,4}$")
READ_MODES = {"r", "rb", "rt", "br", "tr"}
WRITE_MODE_CHARACTERS = set("wxa+")


def _literal_mode_problem(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        if set(node.value) & WRITE_MODE_CHARACTERS:
            return f"opens a file in write mode {node.value!r}"
        if node.value not in READ_MODES:
            return f"opens a file with an unrecognized mode {node.value!r}"
        return None
    return "opens a file with a non-literal mode, which cannot be proven read-only"


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((kw.value for kw in call.keywords if kw.arg == name), None)


def _has_double_star(call: ast.Call) -> bool:
    return any(keyword.arg is None for keyword in call.keywords)


def _strict_open_problem(call: ast.Call) -> str | None:
    """A known opener (`open`, `io.open`, `zipfile.ZipFile`...): the mode must be a literal."""
    if _has_double_star(call) or any(isinstance(arg, ast.Starred) for arg in call.args):
        return "opens a file with * or ** arguments, so the mode cannot be checked"
    mode = _keyword(call, "mode")
    if mode is not None:
        return _literal_mode_problem(mode)
    return _literal_mode_problem(call.args[1]) if len(call.args) > 1 else None


def _method_open_problem(call: ast.Call) -> str | None:
    """`.open(...)` on an unknown receiver (`pdfplumber.open(stream)`, `zf.open(info)`,
    `Path.open('w')`): only a literal write or unrecognized mode-like string in the first two
    positional arguments, a non-literal `mode=` or `**` arguments are violations; a non-literal
    positional argument is taken as the thing to open."""
    if _has_double_star(call):
        return "opens with ** arguments, so the mode cannot be checked"
    mode = _keyword(call, "mode")
    if mode is not None:
        return _literal_mode_problem(mode)
    for arg in call.args[:2]:
        mode_like = (
            isinstance(arg, ast.Constant)
            and isinstance(arg.value, str)
            and MODE_LIKE.match(arg.value) is not None
        )
        problem = _literal_mode_problem(arg) if mode_like else None
        if problem:
            return problem
    return None


def _os_open_problem(call: ast.Call, names: _Names) -> str | None:
    if _has_double_star(call) or any(isinstance(arg, ast.Starred) for arg in call.args):
        return "os.open with * or ** arguments, so the flags cannot be checked"
    flags = _keyword(call, "flags")
    if flags is None and len(call.args) > 1:
        flags = call.args[1]
    if flags is None or names.qualified(flags) not in READ_ONLY_OS_FLAGS:
        return "os.open with flags other than os.O_RDONLY may write to disk"
    return None


def find_disk_writes(tree: ast.Module, package: str | None = None) -> list[Violation]:
    """RN-208: every way the module could write a file, as (line, reason)."""
    names = _Names(tree, package)
    violations: list[Violation] = [
        (line, f"imports {module}, which writes to disk or starts a process")
        for line, module in _imported_modules(tree, package)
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
        problem: str | None = None
        if qualified in DISK_CALLS:
            problem = f"calls {qualified}, which writes to disk or starts a process"
        elif qualified == "os.open":
            problem = _os_open_problem(node, names)
        elif qualified in OPEN_WITH_MODE_SECOND:
            problem = _strict_open_problem(node)
        elif isinstance(node.func, ast.Attribute) and node.func.attr == "open":
            problem = _method_open_problem(node)
        elif isinstance(node.func, ast.Attribute) and node.func.attr in DISK_METHODS:
            problem = f"calls .{node.func.attr}(), which writes to disk"
        if problem:
            violations.append((node.lineno, problem))
    violations.extend(_dynamic_code(tree, names))
    return sorted(violations)


# ---------------------------------------------------------------- RN-804: no logging or print

LOG_MODULES = {"logging", "loguru", "structlog", "warnings", "traceback", "pprint", "faulthandler"}
LOG_HELPER_MODULE_PARTS = {"logging", "log", "logs", "logger", "observability", "telemetry"}
"""A `gradus.*` module with one of these parts is a logging helper."""
LOG_HELPER_NAMES = {"log", "logger", "get_logger", "getLogger"}
LOG_METHODS = {"debug", "info", "warning", "warn", "error", "exception", "critical", "log"}
NUMERIC_MODULES = {"math", "cmath", "numpy"}
"""`math.log(x)` is a logarithm, not a log."""
PRINT = {"print", "builtins.print"}
STANDARD_STREAMS = {"sys.stdout", "sys.stderr", "sys.__stdout__", "sys.__stderr__"}


LIBRARY_LOG_SILENCERS = {"adapters/reading/pdf_reader.py": "pypdf"}
"""RN-804 (task 04.5): a module that may `import logging` only to mute a library that logs parts
of the document. There, `import logging` is allowed when every use of `logging` is the statement
`logging.getLogger("<library>").setLevel(<level>)`, where the level is an int literal above
CRITICAL (50) or a module-level `Final` name bound to one; any other use, a lower level, a
`from logging import ...`, or a logging method keeps it a violation. Muting emits nothing; it
keeps the library from emitting."""

_CRITICAL = 50


def _is_mute_level(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > _CRITICAL


def _final_mute_levels(tree: ast.Module) -> set[str]:
    """Module-level names declared `Final` and bound to an int literal above CRITICAL."""
    names: set[str] = set()
    for node in tree.body:
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and isinstance(node.value, ast.Constant)
            and _is_mute_level(node.value.value)
            and (
                (isinstance(node.annotation, ast.Name) and node.annotation.id == "Final")
                or (isinstance(node.annotation, ast.Attribute) and node.annotation.attr == "Final")
            )
        ):
            names.add(node.target.id)
    return names


def _muted_logging_name(node: ast.AST, library: str, levels: set[str]) -> ast.Name | None:
    """The `logging` name of `logging.getLogger("<library>").setLevel(<level above CRITICAL>)`,
    or None."""
    if not (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "setLevel"
        and len(node.args) == 1
        and not node.keywords
    ):
        return None
    level = node.args[0]
    if not (
        (isinstance(level, ast.Constant) and _is_mute_level(level.value))
        or (isinstance(level, ast.Name) and level.id in levels)
    ):
        return None
    inner = node.func.value
    if (
        isinstance(inner, ast.Call)
        and isinstance(inner.func, ast.Attribute)
        and inner.func.attr == "getLogger"
        and isinstance(inner.func.value, ast.Name)
        and inner.func.value.id == "logging"
        and len(inner.args) == 1
        and not inner.keywords
        and isinstance(inner.args[0], ast.Constant)
        and inner.args[0].value == library
    ):
        return inner.func.value
    return None


def _muting_import_lines(tree: ast.Module, library: str | None) -> set[int]:
    """The lines of `import logging` allowed by `LIBRARY_LOG_SILENCERS`: none unless every use of
    the `logging` name is a mute call for `library`."""
    if library is None:
        return set()
    lines = {
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        and any(alias.name == "logging" and alias.asname is None for alias in node.names)
    }
    levels = _final_mute_levels(tree)
    allowed_uses = {
        id(name)
        for node in ast.walk(tree)
        if (name := _muted_logging_name(node, library, levels)) is not None
    }
    uses = [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "logging"]
    if not uses or any(id(node) not in allowed_uses for node in uses):
        return set()
    return lines


def find_logging_or_print(
    tree: ast.Module, package: str | None = None, *, silenced_library: str | None = None
) -> list[Violation]:
    """RN-804: logging (direct or through a helper), warnings, tracebacks, `print` and the
    standard streams, as (line, reason). With `silenced_library`, `import logging` used only to
    mute that library's logger is allowed (`LIBRARY_LOG_SILENCERS`)."""
    names = _Names(tree, package)
    violations: list[Violation] = []
    muting_lines = _muting_import_lines(tree, silenced_library)
    for line, module in _imported_modules(tree, package):
        parts = module.split(".")
        if module == "logging" and line in muting_lines:
            continue
        if parts[0] in LOG_MODULES:
            violations.append((line, f"imports {module}, which writes text to a log or console"))
        elif parts[0] == "gradus" and set(parts[1:]) & LOG_HELPER_MODULE_PARTS:
            violations.append((line, f"imports {module}, a logging helper"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if node.module == "sys" and f"sys.{alias.name}" in STANDARD_STREAMS:
                    violations.append((node.lineno, f"imports sys.{alias.name}, a console stream"))
                elif alias.name in LOG_HELPER_NAMES:
                    violations.append((node.lineno, f"imports {alias.name}, a logging helper"))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            receiver = names.qualified(node.func.value)
            numeric = receiver is not None and _top(receiver) in NUMERIC_MODULES
            if node.func.attr in LOG_METHODS and not numeric:
                violations.append((node.lineno, f"calls .{node.func.attr}(), a logging method"))
        if isinstance(node, ast.Name | ast.Attribute) and isinstance(node.ctx, ast.Load):
            qualified = names.qualified(node)
            if qualified in PRINT:
                violations.append((node.lineno, "uses print(), which writes to the console"))
            elif qualified in STANDARD_STREAMS:
                violations.append((node.lineno, f"uses {qualified}, a console stream"))
    violations.extend(_dynamic_code(tree, names))
    return sorted(violations)


# ---------------------------------------------------------------- RN-205: AnonymizedText

ANONYMIZED_TEXT = "AnonymizedText"
ANONYMIZER_MODULE = "gradus.ports.anonymizer"
REPLACE_CALLS = {"dataclasses.replace", "copy.replace"}
TYPE_CHECKS = {"isinstance", "issubclass"}
STRING_LOOKUPS = {"getattr", "cast", "typing.cast", "setattr", "delattr"}
VALIDATING_BASES = {"BaseModel", "RootModel", "TypedDict"}
"""Bases whose annotated fields pydantic fills from raw dicts or JSON."""
PYDANTIC_DATACLASSES = {"pydantic.dataclasses.dataclass", "pydantic.dataclass"}
PYDANTIC_VALIDATORS = {
    "pydantic.TypeAdapter",
    "pydantic.validate_call",
    "pydantic.parse_obj_as",
    "pydantic.create_model",
}
"""pydantic entry points that build any annotated type, aliases of `AnonymizedText` included."""


def _subtree_ids(node: ast.AST | None) -> set[int]:
    return {id(child) for child in ast.walk(node)} if node is not None else set()


def _is_type_expression(value: ast.expr) -> bool:
    """`list[X]` or `X | None`: neither builds an `X` when called."""
    return isinstance(value, ast.Subscript) or (
        isinstance(value, ast.BinOp) and isinstance(value.op, ast.BitOr)
    )


def _annotation_ids(tree: ast.Module) -> set[int]:
    """The nodes inside type annotations and type aliases, where naming a type builds nothing.

    Type aliases: `type X = ...` and `X = list[AnonymizedText]` or `X = A | B` (a subscript or
    a union is not callable). A bare `X = AnonymizedText` is an alias that builds, not this.
    """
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
        elif isinstance(node, ast.TypeAlias) or (
            isinstance(node, ast.Assign) and _is_type_expression(node.value)
        ):
            ids |= _subtree_ids(node.value)
    return ids


def _harmless_reference_ids(tree: ast.Module, names: _Names) -> set[int]:
    """Annotations, type aliases, the type of `isinstance`/`issubclass` and `match` patterns."""
    ids = _annotation_ids(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if names.qualified(node.func) in TYPE_CHECKS and len(node.args) == 2:
                ids |= _subtree_ids(node.args[1])
        elif isinstance(node, ast.MatchClass):
            ids |= _subtree_ids(node.cls)
    return ids


def _mentions(node: ast.AST, identifier: str) -> bool:
    """A name, attribute or string (annotation, docstring) that names `identifier`."""
    if isinstance(node, ast.Name):
        return node.id == identifier
    if isinstance(node, ast.Attribute):
        return node.attr == identifier
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return re.search(rf"\b{identifier}\b", node.value) is not None
    return False


def _string_lookup(call: ast.Call, names: _Names, identifiers: Iterable[str]) -> str | None:
    """A `getattr(module, "AnonymizedText")` or `cast("AnonymizedText", ...)` style reference."""
    if names.qualified(call.func) not in STRING_LOOKUPS:
        return None
    for arg in call.args:
        for identifier in identifiers:
            if isinstance(arg, ast.Constant) and _mentions(arg, identifier):
                return identifier
    return None


def _is_star_import_of_anonymizer(node: ast.AST, package: str | None) -> bool:
    if not isinstance(node, ast.ImportFrom):
        return False
    module = _absolute_module(node, package) or node.module or ""
    return module.split(".")[-1] == "anonymizer" and any(a.name == "*" for a in node.names)


def _is_star_import_of_session_memory(node: ast.ImportFrom, package: str | None) -> bool:
    """`from gradus.use_cases.session_memory import *` (relative forms resolved), which brings
    `SessionMemory` in without naming it (task 04.13)."""
    module = _absolute_module(node, package) or node.module or ""
    return module.split(".")[-1] == "session_memory" and any(a.name == "*" for a in node.names)


def _imports_anonymizer_module(node: ast.AST, package: str | None) -> bool:
    """`import gradus.ports.anonymizer` or `from gradus.ports import anonymizer`, relative
    forms resolved: the whole module, through which every type is reachable."""
    if isinstance(node, ast.Import):
        return any(alias.name == ANONYMIZER_MODULE for alias in node.names)
    if isinstance(node, ast.ImportFrom):
        module = _absolute_module(node, package)
        return module == "gradus.ports" and any(a.name == "anonymizer" for a in node.names)
    return False


def _touches_anonymized_text(tree: ast.Module, package: str | None = None) -> bool:
    """The module names `AnonymizedText` anywhere or imports from the anonymizer port."""
    for node in ast.walk(tree):
        if _mentions(node, ANONYMIZED_TEXT) or _imports_anonymizer_module(node, package):
            return True
        if isinstance(node, ast.ImportFrom):
            if any(alias.name == ANONYMIZED_TEXT for alias in node.names):
                return True
            if _absolute_module(node, package) == ANONYMIZER_MODULE:
                return True
    return False


def _base_name(base: ast.expr, names: _Names) -> str | None:
    if isinstance(base, ast.Subscript):  # RootModel[...], Generic[...]
        base = base.value
    qualified = names.qualified(base)
    return qualified.rsplit(".", 1)[-1] if qualified else None


def _is_validated_class(node: ast.ClassDef, names: _Names) -> bool:
    """A pydantic model, a `TypedDict` or a pydantic dataclass: its fields are built from raw
    data."""
    if any(_base_name(base, names) in VALIDATING_BASES for base in node.bases):
        return True
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if names.qualified(target) in PYDANTIC_DATACLASSES:
            return True
    return False


def find_anonymized_text_construction(
    tree: ast.Module, package: str | None = None, *, defines_it: bool = False
) -> list[Violation]:
    """RN-205: any use of `AnonymizedText` that could build one, as (line, reason).

    Allowed: naming it in an annotation or type alias, in `isinstance`/`issubclass` and in a
    `match` class pattern, and importing it under its own name. Anything else (a call, an alias,
    a subclass, `cast`, `functools.partial`, `getattr` by name, a star import, a class of the
    same name outside its definition module, a field of a pydantic model or `TypedDict`, and any
    pydantic validator in a module that names it) is only for `adapters/anonymization`.
    """
    names = _Names(tree, package)
    harmless = _harmless_reference_ids(tree, names)
    touches = _touches_anonymized_text(tree, package)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            violations.extend(
                (node.lineno, f"imports AnonymizedText as {alias.asname}, which hides its use")
                for alias in node.names
                if alias.name == ANONYMIZED_TEXT and alias.asname
            )
            if _is_star_import_of_anonymizer(node, package):
                violations.append((node.lineno, "star import from the anonymizer port"))
            if _is_star_import_of_session_memory(node, package):
                violations.append((node.lineno, "star import from the session memory"))
        elif isinstance(node, ast.ClassDef):
            if node.name == ANONYMIZED_TEXT and not defines_it:
                violations.append((node.lineno, "defines another class named AnonymizedText"))
            if _is_validated_class(node, names):
                violations.extend(
                    (inner.lineno, "pydantic or TypedDict field builds AnonymizedText from data")
                    for inner in ast.walk(node)
                    if isinstance(inner, ast.expr) and _mentions(inner, ANONYMIZED_TEXT)
                )
        elif isinstance(node, ast.Name | ast.Attribute):
            if _mentions(node, ANONYMIZED_TEXT) and id(node) not in harmless:
                violations.append((node.lineno, "builds, aliases or rebinds AnonymizedText"))
            elif touches and names.qualified(node) in PYDANTIC_VALIDATORS:
                violations.append((node.lineno, "pydantic validator next to AnonymizedText"))
        elif isinstance(node, ast.Call) and _string_lookup(node, names, [ANONYMIZED_TEXT]):
            violations.append((node.lineno, "reaches AnonymizedText by its name in a string"))
    return sorted(violations)


def _parents(tree: ast.Module) -> dict[int, ast.AST]:
    return {id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}


def _enclosing_method(
    node: ast.AST, parents: dict[int, ast.AST]
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    """The function around `node`, if it is defined directly in a class body."""
    current: ast.AST | None = parents.get(id(node))
    while current is not None and not isinstance(current, ast.FunctionDef | ast.AsyncFunctionDef):
        current = parents.get(id(current))
    if current is None or not isinstance(parents.get(id(current)), ast.ClassDef):
        return None
    return current


def _allowed_setattr(attribute: ast.Attribute, parents: dict[int, ast.AST]) -> bool:
    """`object.__setattr__(self, ...)` in a method (the frozen dataclass `__post_init__` idiom)
    and `super().__setattr__(...)` inside a `__setattr__` override: both only touch an instance
    of the method's own class."""
    call = parents.get(id(attribute))
    if not isinstance(call, ast.Call) or call.func is not attribute:
        return False
    method = _enclosing_method(call, parents)
    if method is None:
        return False
    receiver = attribute.value
    if isinstance(receiver, ast.Call) and isinstance(receiver.func, ast.Name):
        return receiver.func.id == "super" and method.name == "__setattr__"
    if not (isinstance(receiver, ast.Name) and receiver.id == "object") or not call.args:
        return False
    parameters = [*method.args.posonlyargs, *method.args.args]
    target = call.args[0]
    return bool(parameters) and isinstance(target, ast.Name) and target.id == parameters[0].arg


def find_anonymized_text_mutation(tree: ast.Module, package: str | None = None) -> list[Violation]:
    """RN-205: copies with changes and writes that bypass the frozen `AnonymizedText`, as
    (line, reason).

    Without types the AST cannot tell whether the object is an `AnonymizedText`, so in the
    modules this runs on (see `_mutation_scope`) every `dataclasses.replace`, `copy.replace`,
    `__replace__` and `__setattr__` is a violation, except the two idioms of `_allowed_setattr`.
    """
    names = _Names(tree, package)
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
            elif node.attr == "__setattr__" and not _allowed_setattr(node, parents):
                violations.append((node.lineno, "uses __setattr__ outside the frozen idioms"))
            elif names.qualified(node) in REPLACE_CALLS:
                violations.append((node.lineno, f"uses {names.qualified(node)}"))
    return sorted(violations)


# ---------------------------------------------------------------- RN-803: context and result

CONTEXT_TYPES = (
    "AnonymizationContext",
    "AnonymizationResult",
    "SessionMemory",
    "PreparedResume",
    "PreparedMessage",
)
"""RN-803: the anonymizer's context and result, the session memory that holds the context and
the anonymized resume (task 04.13), and the use case results that hold the memory
(`PreparedResume`, 04.13; `PreparedMessage`, 04.14). `AnonymizedMessage` holds no context."""


def find_context_or_result(tree: ast.Module, package: str | None = None) -> list[Violation]:
    """RN-803: any reference to the anonymizer's context or result, as (line, reason).

    Importing the whole anonymizer port module (relative forms resolved) is also a violation:
    through it, the context and the result are reachable without naming them in an import.
    """
    names = _Names(tree, package)
    annotations = _annotation_ids(tree)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if _imports_anonymizer_module(node, package):
            violations.append((line, "imports the whole anonymizer port module"))
        if isinstance(node, ast.ImportFrom):
            violations.extend(
                (node.lineno, f"imports {alias.name}")
                for alias in node.names
                if alias.name in CONTEXT_TYPES
            )
            if _is_star_import_of_anonymizer(node, package):
                violations.append((node.lineno, "star import from the anonymizer port"))
            if _is_star_import_of_session_memory(node, package):
                violations.append((node.lineno, "star import from the session memory"))
        elif isinstance(node, ast.Name | ast.Attribute):
            found = next((name for name in CONTEXT_TYPES if _mentions(node, name)), None)
            if found:
                violations.append((node.lineno, f"uses {found}"))
        elif isinstance(node, ast.Call) and (found := _string_lookup(node, names, CONTEXT_TYPES)):
            violations.append((node.lineno, f"reaches {found} by its name in a string"))
        elif id(node) in annotations and any(_mentions(node, name) for name in CONTEXT_TYPES):
            violations.append((line, "names the context or result in an annotation"))
    return sorted(violations)


# ---------------------------------------------------------------- RN-803: no messages in storage

PERSISTENCE_BANNED_TYPES = ("AnonymizedText", "AnonymizedMessage", "PreparedMessage")
"""RN-803 (task 04.14, from its privacy review): the full conversation messages, and the full
resume text (original or anonymized) after the session, are never stored. Persistence never
names the anonymized text nor the message types: an evidence excerpt is stored as the plain
`str` of `Evidence.excerpt` (RN-302: after creation, the stored excerpt is the evidence itself),
so storage needs none of them."""


def find_persistence_banned(tree: ast.Module, package: str | None = None) -> list[Violation]:
    """RN-803: any reference to a type of `PERSISTENCE_BANNED_TYPES` (imported, star-imported
    from its module, used, named in an annotation or reached by its name in a string), as
    (line, reason)."""
    names = _Names(tree, package)
    annotations = _annotation_ids(tree)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.ImportFrom):
            violations.extend(
                (node.lineno, f"imports {alias.name}")
                for alias in node.names
                if alias.name in PERSISTENCE_BANNED_TYPES
            )
            if _is_star_import_of_anonymizer(node, package):
                violations.append((node.lineno, "star import from the anonymizer port"))
            if _is_star_import_of_session_memory(node, package):
                violations.append((node.lineno, "star import from the session memory"))
        elif isinstance(node, ast.Name | ast.Attribute):
            found = next((n for n in PERSISTENCE_BANNED_TYPES if _mentions(node, n)), None)
            if found:
                violations.append((node.lineno, f"uses {found}"))
        elif isinstance(node, ast.Call) and (
            found := _string_lookup(node, names, PERSISTENCE_BANNED_TYPES)
        ):
            violations.append((node.lineno, f"reaches {found} by its name in a string"))
        elif id(node) in annotations and any(
            _mentions(node, name) for name in PERSISTENCE_BANNED_TYPES
        ):
            violations.append((line, "names a message or anonymized text in an annotation"))
    return sorted(violations)


# ---------------------------------------------------------------- RN-803: dataclass dumps

DATACLASS_DUMPS = {"dataclasses.asdict", "dataclasses.astuple"}


def find_dataclass_dump(tree: ast.Module, package: str | None = None) -> list[Violation]:
    """RN-803: any reference to `dataclasses.asdict` or `astuple` (imported, aliased or reached
    by its name in a string), as (line, reason)."""
    names = _Names(tree, package)
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and _absolute_module(node, package) == "dataclasses":
            violations.extend(
                (node.lineno, f"imports dataclasses.{alias.name}")
                for alias in node.names
                if alias.name in {"asdict", "astuple", "*"}
            )
        elif isinstance(node, ast.Attribute) and names.qualified(node) in DATACLASS_DUMPS:
            violations.append((node.lineno, f"uses {names.qualified(node)}"))
        elif isinstance(node, ast.Call) and (
            found := _string_lookup(node, names, ("asdict", "astuple"))
        ):
            violations.append((node.lineno, f"reaches {found} by its name in a string"))
    return sorted(violations)


# ---------------------------------------------------------------- RN-804: chained ClientError

CLIENT_ERROR = "ClientError"


def _names_client_error(node: ast.expr | None) -> bool:
    """`ClientError`, `ClientError(...)`, `client.ClientError` or `client.ClientError(...)`."""
    if isinstance(node, ast.Call):
        node = node.func
    if isinstance(node, ast.Name):
        return node.id == CLIENT_ERROR
    return isinstance(node, ast.Attribute) and node.attr == CLIENT_ERROR


def _is_from_none(cause: ast.expr | None) -> bool:
    return isinstance(cause, ast.Constant) and cause.value is None


def find_chained_client_error(tree: ast.Module, package: str | None = None) -> list[Violation]:
    """RN-804: a `raise ClientError` inside an `except` handler without `from None`, as
    (line, reason). Without it, the provider's error, which may quote the request, travels in
    `__cause__` or `__context__`. Functions defined inside the handler are not its body."""
    violations: list[Violation] = []

    def visit(node: ast.AST, in_handler: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
                visit(child, False)
            elif isinstance(child, ast.ExceptHandler):
                visit(child, True)
            else:
                if (
                    in_handler
                    and isinstance(child, ast.Raise)
                    and _names_client_error(child.exc)
                    and not _is_from_none(child.cause)
                ):
                    violations.append(
                        (child.lineno, "raises ClientError in except without from None")
                    )
                visit(child, in_handler)

    visit(tree, False)
    return sorted(violations)


# ---------------------------------------------------------------- RN-204: requests only from render

CLIENT_MODULE = "gradus.adapters.llm.client"
PROMPTS_MODULE = "gradus.adapters.llm.prompts"
LLM_PACKAGE = "gradus.adapters.llm"
REQUEST_TYPES = ("Message", "ClientRequest")
"""RN-204 (task 05.4, from the 05.2 privacy review): the types that carry text out of the
process. They accept any `str`, so only the module that fills them from `render`, whose person
variables take only `AnonymizedText`, may build them. At runtime they also require the private
`_REQUEST_KEY` and refuse a second `__init__`."""

REQUEST_KEY = "_REQUEST_KEY"
"""The construction key of `Message` and `ClientRequest` (`adapters/llm/client.py`)."""

PROMPT_TYPES = ("Prompt", "RenderedPrompt")
"""RN-204 (05.4 privacy review): a prompt is built only by `load_prompt` and `render`; at
runtime `render` also refuses a `Prompt` that `load_prompt` did not issue, or one changed
after."""

GUARDED_TYPE_NAMES = (*REQUEST_TYPES, *PROMPT_TYPES, "LLMClient")
"""A module that names any of these gets the `replace`/`__setattr__` check
(`find_anonymized_text_mutation`)."""

REQUEST_BUILDERS = frozenset({"adapters/llm/structured.py"})
"""The only module that may build a `Message` or a `ClientRequest` (or name `_REQUEST_KEY`)."""

KEY_OWNER = "adapters/llm/client.py"
"""The module that defines and checks `_REQUEST_KEY`; it names it but builds no request."""

PROMPT_BUILDERS = frozenset({"adapters/llm/prompts.py"})
"""The only module that may build a `Prompt` or a `RenderedPrompt`."""

REQUEST_SENDERS = frozenset({"adapters/llm/structured.py", "adapters/llm/recorder.py"})
"""The only modules that may call `.complete`: the structured call, and the recorder, which
forwards the request it received (a path allow-list, not a shape rule)."""

COMPLETE = "complete"
DEFINITION_MODULES = {CLIENT_MODULE: REQUEST_TYPES, PROMPTS_MODULE: PROMPT_TYPES}

EVALUATION = ROOT.parents[1] / "evaluation"
"""`backend/evaluation` (stages 03, 04, 06 and 13): it drives the LLM adapter in the runner, so
the request guards scan it too."""


def _guarded_type(node: ast.Name | ast.Attribute, names: _Names, package: str | None) -> str | None:
    """The guarded type `node` names: imported from its definition module (aliases resolved),
    reached as an attribute of it, or named bare inside the LLM adapter package."""
    qualified = names.qualified(node) or ""
    for module, types in DEFINITION_MODULES.items():
        for name in types:
            if qualified == f"{module}.{name}":
                return name
    in_llm_package = package == LLM_PACKAGE or (package or "").startswith(f"{LLM_PACKAGE}.")
    if isinstance(node, ast.Name) and in_llm_package and node.id in (*REQUEST_TYPES, *PROMPT_TYPES):
        return node.id
    return None


def find_client_request_use(
    tree: ast.Module,
    package: str | None = None,
    *,
    may_build_requests: bool = False,
    may_build_prompts: bool = False,
    may_send: bool = False,
    may_name_key: bool = False,
) -> list[Violation]:
    """RN-204: building a `Message`/`ClientRequest`/`Prompt`/`RenderedPrompt`, naming
    `_REQUEST_KEY` or touching `.complete`, as (line, reason).

    Allowed everywhere: naming the types in annotations, type aliases, `isinstance` and `match`
    patterns, and importing them under their own name. Everything else needs the permission of
    the module (`REQUEST_BUILDERS`, `PROMPT_BUILDERS`, `REQUEST_SENDERS`). An import alias is
    always a violation.
    """
    names = _Names(tree, package)
    harmless = _harmless_reference_ids(tree, names)
    allowed = {
        *(REQUEST_TYPES if may_build_requests else ()),
        *((REQUEST_KEY,) if may_build_requests or may_name_key else ()),
        *(PROMPT_TYPES if may_build_prompts else ()),
        *((COMPLETE,) if may_send else ()),
    }
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name in GUARDED_TYPE_NAMES and alias.asname:
                    violations.append(
                        (node.lineno, f"imports {alias.name} as {alias.asname}, hiding its use")
                    )
                elif alias.name == REQUEST_KEY and REQUEST_KEY not in allowed:
                    violations.append((node.lineno, f"imports {REQUEST_KEY}"))
        elif isinstance(node, ast.Attribute) and node.attr == COMPLETE:
            if COMPLETE not in allowed:
                violations.append((node.lineno, "calls or references .complete"))
        elif isinstance(node, ast.Name | ast.Attribute):
            key = node.id if isinstance(node, ast.Name) else node.attr
            if key == REQUEST_KEY and REQUEST_KEY not in allowed:
                violations.append((node.lineno, f"uses {REQUEST_KEY}"))
                continue
            found = _guarded_type(node, names, package)
            if found and found not in allowed and id(node) not in harmless:
                violations.append((node.lineno, f"builds, aliases or rebinds {found}"))
        elif isinstance(node, ast.Call):
            found = _string_lookup(
                node, names, [*REQUEST_TYPES, *PROMPT_TYPES, REQUEST_KEY, COMPLETE]
            )
            if found and found not in allowed:
                violations.append((node.lineno, f"reaches {found} by its name in a string"))
    return sorted(violations)


RECONSTRUCTORS = ("__init__", "__new__")


def _is_super_call(node: ast.expr) -> bool:
    return (
        isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "super"
    )


def find_reconstruction(tree: ast.Module, package: str | None = None) -> list[Violation]:
    """RN-204 (05.4 privacy review): ways to build or rewrite an object without naming its
    type, as (line, reason): `x.__init__`/`x.__new__` other than on `super()`, any
    `x.__class__` and a direct `type(x)(...)` call. Checked in every module."""
    violations: list[Violation] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            if node.attr in RECONSTRUCTORS and not _is_super_call(node.value):
                violations.append((node.lineno, f"uses .{node.attr} outside super()"))
            elif node.attr == "__class__":
                violations.append((node.lineno, "uses .__class__, which builds without a name"))
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Call)
            and isinstance(node.func.func, ast.Name)
            and node.func.func.id == "type"
            and len(node.func.args) == 1
        ):
            violations.append((node.lineno, "calls type(x)(...), which builds without a name"))
    return sorted(violations)


def _names_guarded_type(tree: ast.Module) -> bool:
    """The module names a guarded type anywhere (code, import, annotation or string)."""
    return any(
        _mentions(node, name)
        or (isinstance(node, ast.ImportFrom) and any(a.name == name for a in node.names))
        for node in ast.walk(tree)
        for name in GUARDED_TYPE_NAMES
    )


def _request_guard_files() -> list[tuple[Path, str, str]]:
    """Every module of `src/gradus` and `backend/evaluation`, with its package and the path the
    allow-lists use (relative to `src/gradus`; `evaluation/...` for the evaluation)."""
    files = [
        (file, _package_of(file), file.relative_to(ROOT).as_posix()) for file in _all_source_files()
    ]
    for file in sorted(EVALUATION.rglob("*.py")) if EVALUATION.is_dir() else []:
        relative = file.relative_to(EVALUATION.parent)
        files.append((file, ".".join(relative.with_suffix("").parts[:-1]), relative.as_posix()))
    return files


# ---------------------------------------------------------------- scopes


def _anonymized_text_scope() -> list[Path]:
    """Every source file except the anonymizer adapter, which builds `AnonymizedText`."""
    return [file for file in _all_source_files() if not _is_under(file, ANONYMIZER_FOLDER)]


def _mutation_scope() -> list[Path]:
    """RN-205: the modules where a `replace` or `__setattr__` could reach an `AnonymizedText`:
    those that name it or import the anonymizer port, plus every module of `adapters/llm` and
    `use_cases` (which receive it through results without naming it). Never the domain (it
    cannot import the port; import-linter) nor the anonymizer adapter."""
    return [
        file
        for file in _anonymized_text_scope()
        if not _is_under(file, "domain")
        and (
            any(_is_under(file, folder) for folder in ALWAYS_MUTATION_CHECKED)
            or _touches_anonymized_text(_parse(file), _package_of(file))
        )
    ]


def _stage_4_deliverables() -> str:
    text = STAGE_4_PLAN.read_text(encoding="utf-8")
    return text.split("## Deliverables", 1)[1].split("## Tasks", 1)[0]


def test_rn208_scanned_resume_folders_are_stage_4_deliverables() -> None:
    """A typo in a folder name would make a guard pass over nothing."""
    deliverables = _stage_4_deliverables()
    for folder in {*DISK_FREE_FOLDERS, *LOG_FREE_FOLDERS, ANONYMIZER_FOLDER}:
        assert f"{folder}/" in deliverables, f"{folder} is not a stage 4 deliverable"
    assert (ROOT / ANONYMIZED_TEXT_DEFINITION).is_file()


def test_rn208_scanned_llm_folders_are_stage_5_deliverables() -> None:
    """A typo in the LLM folder would make its disk guard pass over nothing."""
    text = STAGE_5_PLAN.read_text(encoding="utf-8")
    deliverables = text.split("## Deliverables", 1)[1].split("## Tasks", 1)[0]
    for folder in LLM_FOLDERS:
        assert f"{folder}/" in deliverables, f"{folder} is not a stage 5 deliverable"
        assert (ROOT / folder).is_dir()


def test_rn803_scanned_folders_are_in_the_planned_structure() -> None:
    structure = (REPOSITORY / "CLAUDE.md").read_text(encoding="utf-8")
    for folder in {*CONTEXT_FREE_FOLDERS, *ALWAYS_MUTATION_CHECKED}:
        assert f"{folder.split('/')[-1]}/" in structure, f"{folder} is not in CLAUDE.md"
        assert (ROOT / folder).parent.is_dir()


def test_rn208_every_existing_adapter_folder_is_classified() -> None:
    """A new adapter folder must join a scanned list or `ADAPTERS_WITHOUT_RESUME_TEXT`."""
    scanned = {
        folder.split("/")[1]
        for folder in (
            *DISK_FREE_FOLDERS,
            *LLM_FOLDERS,
            *LOG_FREE_FOLDERS,
            *CONTEXT_FREE_FOLDERS,
        )
        if folder.startswith("adapters/")
    }
    existing = {
        directory.name
        for directory in (ROOT / "adapters").iterdir()
        if directory.is_dir() and not directory.name.startswith("__")
    }
    assert existing <= scanned | ADAPTERS_WITHOUT_RESUME_TEXT, sorted(
        existing - scanned - ADAPTERS_WITHOUT_RESUME_TEXT
    )


def test_rn205_scopes_cover_the_anonymizer_port_and_the_use_cases() -> None:
    assert ROOT / ANONYMIZED_TEXT_DEFINITION in _anonymized_text_scope()
    mutation = _mutation_scope()
    assert ROOT / ANONYMIZED_TEXT_DEFINITION in mutation
    assert any(_is_under(file, "use_cases") for file in mutation)
    assert not any(_is_under(file, "domain") for file in mutation)


# ---------------------------------------------------------------- the guards over the code


def test_rn208_reading_anonymization_and_use_cases_do_not_write_to_disk() -> None:
    violations = _report(_python_files(DISK_FREE_FOLDERS), find_disk_writes)
    assert not violations, "RN-208: the resume stays in memory:\n" + "\n".join(violations)


def test_rn208_llm_adapters_do_not_write_to_disk() -> None:
    files = _python_files(LLM_FOLDERS)
    assert files, "adapters/llm has no Python module: the guard would pass over nothing"
    violations = _report(files, find_disk_writes)
    assert not violations, "RN-208: the LLM adapter keeps its records in memory:\n" + "\n".join(
        violations
    )


def test_rn804_llm_adapters_do_not_use_logging_or_print() -> None:
    violations = _report(_python_files(LLM_FOLDERS), find_logging_or_print)
    assert not violations, "RN-804: no text in logs or console:\n" + "\n".join(violations)


def test_rn804_llm_adapters_raise_client_error_from_none_inside_except() -> None:
    violations = _report(_python_files(LLM_FOLDERS), find_chained_client_error)
    assert not violations, "RN-804: ClientError carries no inner error:\n" + "\n".join(violations)


def test_rn204_client_requests_built_only_by_render_and_structured() -> None:
    """Only `structured.py` builds a request, only `prompts.py` builds a prompt, and only
    `structured.py` and the recorder call `.complete`, so every text that leaves the process
    went through `render` (task 05.4). Scans `src/gradus` and `backend/evaluation`."""
    for module in REQUEST_BUILDERS | PROMPT_BUILDERS | REQUEST_SENDERS:
        assert (ROOT / module).is_file(), module
    violations = [
        f"{relative}:{line}: {message}"
        for file, package, relative in _request_guard_files()
        for line, message in find_client_request_use(
            _parse(file),
            package,
            may_build_requests=relative in REQUEST_BUILDERS,
            may_build_prompts=relative in PROMPT_BUILDERS,
            may_send=relative in REQUEST_SENDERS,
            may_name_key=relative == KEY_OWNER,
        )
    ]
    assert not violations, "RN-204: requests come only from render:\n" + "\n".join(violations)


def test_rn204_no_module_rebuilds_an_object_without_naming_its_type() -> None:
    violations = [
        f"{relative}:{line}: {message}"
        for file, package, relative in _request_guard_files()
        for line, message in find_reconstruction(_parse(file), package)
    ]
    assert not violations, "RN-204: no __init__, __new__ or __class__ tricks:\n" + "\n".join(
        violations
    )


def test_rn204_modules_naming_requests_prompts_or_clients_get_the_mutation_check() -> None:
    """`dataclasses.replace` and `object.__setattr__` on a request or a prompt, in any module
    that names one of their types (outside the idioms of `_allowed_setattr`)."""
    scoped = [
        (file, package, relative)
        for file, package, relative in _request_guard_files()
        if _names_guarded_type(_parse(file))
    ]
    assert any(relative == "adapters/llm/structured.py" for _, _, relative in scoped)
    violations = [
        f"{relative}:{line}: {message}"
        for file, package, relative in scoped
        for line, message in find_anonymized_text_mutation(_parse(file), package)
    ]
    assert not violations, "RN-204: no replace or setattr on requests:\n" + "\n".join(violations)


def test_rn204_request_guards_scan_the_evaluation_package() -> None:
    assert EVALUATION.is_dir()
    relatives = {relative for _, _, relative in _request_guard_files()}
    assert "evaluation/synthetic.py" in relatives
    packages = {
        package
        for _, package, relative in _request_guard_files()
        if relative.startswith("evaluation/")
    }
    assert "evaluation" in packages


def test_rn804_reading_and_anonymization_do_not_use_logging_or_print() -> None:
    violations = [
        f"{file.relative_to(ROOT)}:{line}: {message}"
        for file in _python_files(LOG_FREE_FOLDERS)
        for line, message in find_logging_or_print(
            _parse(file),
            package=_package_of(file),
            silenced_library=LIBRARY_LOG_SILENCERS.get(file.relative_to(ROOT).as_posix()),
        )
    ]
    assert not violations, "RN-804: no text in logs or console:\n" + "\n".join(violations)


def test_rn804_library_log_silencers_exist_in_scanned_folders() -> None:
    """A typo in `LIBRARY_LOG_SILENCERS` would leave an allowance pointing at nothing."""
    for module in LIBRARY_LOG_SILENCERS:
        assert (ROOT / module).is_file(), module
        assert any(_is_under(ROOT / module, folder) for folder in LOG_FREE_FOLDERS), module


def test_rn205_anonymized_text_is_only_built_in_the_anonymizer() -> None:
    violations = [
        f"{file.relative_to(ROOT)}:{line}: {message}"
        for file in _anonymized_text_scope()
        for line, message in find_anonymized_text_construction(
            _parse(file),
            _package_of(file),
            defines_it=file == ROOT / ANONYMIZED_TEXT_DEFINITION,
        )
    ]
    violations += _report(_mutation_scope(), find_anonymized_text_mutation)
    assert not violations, (
        "RN-205: only adapters/anonymization builds an AnonymizedText:\n" + "\n".join(violations)
    )


def test_rn803_context_and_result_stay_out_of_llm_and_persistence() -> None:
    violations = _report(_python_files(CONTEXT_FREE_FOLDERS), find_context_or_result)
    assert not violations, "RN-803: the marker map stays in memory:\n" + "\n".join(violations)


def test_rn803_persistence_does_not_dump_dataclasses() -> None:
    violations = _report(_python_files(PERSISTENCE_FOLDERS), find_dataclass_dump)
    assert not violations, "RN-803: no asdict/astuple in persistence:\n" + "\n".join(violations)


def test_rn803_persistence_does_not_name_messages_or_anonymized_text() -> None:
    violations = _report(_python_files(PERSISTENCE_FOLDERS), find_persistence_banned)
    assert not violations, "RN-803: messages are never stored:\n" + "\n".join(violations)


def test_rn803_persistence_folders_are_context_free() -> None:
    """The dump guard covers a folder the context guard also covers."""
    assert set(PERSISTENCE_FOLDERS) <= set(CONTEXT_FREE_FOLDERS)


# ---------------------------------------------------------------- the checkers, on snippets

SNIPPET_PACKAGE = "gradus.adapters.llm"
"""Snippets are parsed as a module of this package, so `from ...ports import x` resolves to
`gradus.ports`."""


def _check(checker: Checker, source: str) -> list[Violation]:
    return checker(ast.parse(textwrap.dedent(source)), package=SNIPPET_PACKAGE)


def _module_of(dotted: str) -> str:
    return dotted.rsplit(".", 1)[0]


DISK_WRITES = {
    "open_write": "open(path, 'w')",
    "open_append": "open(path, 'a')",
    "open_exclusive": "open(path, 'xb')",
    "open_update": "open(path, 'r+')",
    "open_unrecognized_mode": "open(p, 'q')",
    "open_mode_like_but_invalid": "open(p, 'bt')",
    "open_mode_keyword": "open(path, mode='wb')",
    "open_mode_variable": "open(path, mode)",
    "open_mode_keyword_variable": "open(path, mode=chosen)",
    "open_unpacked_kwargs": "open(path, **options)",
    "open_unpacked_args": "open(*arguments)",
    "open_imported_from_io": "from io import open as o\no(path, 'w')",
    "path_open_write": "Path(path).open('w')",
    "path_open_mode_keyword": "Path(path).open(mode='a')",
    "path_open_mode_keyword_variable": "Path(path).open(mode=chosen)",
    "method_open_unpacked_kwargs": "archive.open(name, **options)",
    "method_open_invalid_mode_like": "archive.open(name, 'bt')",
    "zip_member_open_write": "archive.open('word/document.xml', 'w')",
    "os_open_write_flags": "import os\nos.open(path, os.O_WRONLY | os.O_CREAT)",
    "os_open_flags_variable": "import os\nos.open(path, flags)",
    "os_open_unpacked_args": "import os\nos.open(*arguments)",
    "os_open_unpacked_kwargs": "import os\nos.open(path, **options)",
    "os_write_imported": "from os import write\nwrite(fd, data)",
    "tempfile_from": "from tempfile import NamedTemporaryFile",
    "shutil_alias": "import shutil as sh",
    "subprocess_from": "from subprocess import run",
    "pickle_alias": "import pickle as p\np.dump(value, stream)",
    "pickle_from_import": "from pickle import dumps",
    "dynamic_import": "__import__('tempfile')",
    "importlib": "import importlib\nimportlib.import_module(name)",
    "exec": "exec(code)",
    "eval": "eval(code)",
}

DISK_GENERATED = {
    **{f"call_{name}": f"import {_module_of(name)}\n{name}(x)" for name in sorted(DISK_CALLS)},
    **{f"method_{name}": f"target.{name}(x)" for name in sorted(DISK_METHODS)},
    **{f"module_{name}": f"import {name}" for name in sorted(DISK_MODULES)},
    **{
        f"opener_{name}": (
            f"{name}(p, 'w')" if "." not in name else f"import {_module_of(name)}\n{name}(p, 'w')"
        )
        for name in sorted(OPEN_WITH_MODE_SECOND)
    },
}

DISK_ALLOWED = {
    "open_read_default": "open(path)",
    "open_read_binary": "open(path, 'rb')",
    "open_read_keyword": "open(path, mode='r', encoding='utf-8')",
    "path_open_default": "Path(path).open()",
    "path_open_read": "Path(path).open('rb')",
    "pdfplumber_stream": "import io, pdfplumber\npdfplumber.open(io.BytesIO(data))",
    "image_stream": "import io\nfrom PIL import Image\nImage.open(io.BytesIO(b))",
    "zip_member_by_info": "zf.open(info)",
    "zip_member_read": "zf.open(name, 'r')",
    "zip_member_by_keyword": "archive.open(name, mode='r')",
    "zip_member_literal_name": "archive.open('word/document.xml')",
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


@pytest.mark.parametrize("source", DISK_GENERATED.values(), ids=DISK_GENERATED.keys())
def test_rn208_checker_flags_every_listed_writer(source: str) -> None:
    assert _check(find_disk_writes, source)


@pytest.mark.parametrize("source", DISK_ALLOWED.values(), ids=DISK_ALLOWED.keys())
def test_rn208_checker_allows_reading_in_memory(source: str) -> None:
    assert _check(find_disk_writes, source) == []


LOGGING = {
    "logging_from": "from logging import getLogger",
    "logging_submodule": "import logging.handlers",
    "loguru": "from loguru import logger",
    "warnings_call": "import warnings\nwarnings.warn(text)",
    "traceback_call": "import traceback\ntraceback.print_exc()",
    "pprint_from": "from pprint import pprint",
    "print": "print(text)",
    "print_alias": "show = print",
    "builtins_print": "import builtins\nbuiltins.print(text)",
    "stdout_write": "import sys\nsys.stdout.write(text)",
    "stdout_from": "from sys import stdout",
    "dynamic_import": "__import__('logging')",
    "helper_module": "from gradus.observability import record\nrecord(text)",
    "helper_module_relative": "from ...observability import record",
    "helper_logging_module": "import gradus.adapters.logging",
    "helper_name_log": "from gradus.support import log",
    "helper_name_logger": "from gradus.support import logger",
    "helper_name_get_logger": "from gradus.support import get_logger",
    **{f"method_{name}": f"helper.{name}('message', text)" for name in sorted(LOG_METHODS)},
}

LOGGING_GENERATED = {
    **{f"module_{name}": f"import {name}" for name in sorted(LOG_MODULES)},
    **{f"stream_{name}": f"import sys\nstream = {name}" for name in sorted(STANDARD_STREAMS)},
}

LOGGING_ALLOWED = {
    "sys_version": "import sys\nsys.version_info",
    "method_named_print": "report.print_summary()",
    "string_mentioning_print": "label = 'print'",
    "counter": "from collections import Counter\nCounter(types)",
    "logarithm": "import math\nmath.log(x)",
    "log_attribute_read": "level = record.info_count",
}


MUTE = 'import logging\n\ndef read():\n    logging.getLogger("pypdf").setLevel(100)\n'
"""The one use of `logging` that `LIBRARY_LOG_SILENCERS` allows."""

MUTE_WITH_FINAL = (
    "import logging\nfrom typing import Final\n\nLEVEL: Final = 51\n"
    'logging.getLogger("pypdf").setLevel(LEVEL)\n'
)

NOT_MUTING = {
    "other_library": MUTE.replace('"pypdf"', '"other"'),
    "root_logger": MUTE.replace('"pypdf"', ""),
    "level_0": MUTE.replace("setLevel(100)", "setLevel(0)"),
    "level_10": MUTE.replace("setLevel(100)", "setLevel(10)"),
    "level_critical": MUTE.replace("setLevel(100)", "setLevel(50)"),
    "level_string": MUTE.replace("setLevel(100)", "setLevel('DEBUG')"),
    "level_from_logging": MUTE.replace("setLevel(100)", "setLevel(logging.DEBUG)"),
    "level_unknown_name": MUTE.replace("setLevel(100)", "setLevel(level)"),
    "level_name_not_final": MUTE_WITH_FINAL.replace(": Final", ""),
    "level_final_too_low": MUTE_WITH_FINAL.replace("= 51", "= 10"),
    "lower_level_kept_by_name": MUTE + "logging.DEBUG\n",
    "handler_added": MUTE + 'logging.getLogger("pypdf").addHandler(handler)\n',
    "logger_kept": MUTE + 'pdf_logger = logging.getLogger("pypdf")\n',
    "basic_config": MUTE + "logging.basicConfig()\n",
    "log_method": MUTE + 'logging.getLogger("pypdf").warning(text)\n',
    "from_import": 'from logging import getLogger\ngetLogger("pypdf").setLevel(100)\n',
    "aliased_import": 'import logging as log\nlog.getLogger("pypdf").setLevel(100)\n',
    "warnings_too": MUTE + "import warnings\n",
}


def _check_silencing(source: str) -> list[Violation]:
    return find_logging_or_print(
        ast.parse(source), package=SNIPPET_PACKAGE, silenced_library="pypdf"
    )


def test_rn804_checker_allows_only_muting_a_library_logger() -> None:
    assert _check_silencing(MUTE) == []
    assert _check_silencing(MUTE_WITH_FINAL) == []
    assert _check(find_logging_or_print, MUTE), "without the allowance, the import is flagged"


@pytest.mark.parametrize("source", NOT_MUTING.values(), ids=NOT_MUTING.keys())
def test_rn804_checker_flags_logging_beyond_muting(source: str) -> None:
    assert _check_silencing(source)


@pytest.mark.parametrize("source", LOGGING.values(), ids=LOGGING.keys())
def test_rn804_checker_flags_each_logging_or_print(source: str) -> None:
    assert _check(find_logging_or_print, source)


@pytest.mark.parametrize("source", LOGGING_GENERATED.values(), ids=LOGGING_GENERATED.keys())
def test_rn804_checker_flags_every_listed_log_module_and_stream(source: str) -> None:
    assert _check(find_logging_or_print, source)


@pytest.mark.parametrize("source", LOGGING_ALLOWED.values(), ids=LOGGING_ALLOWED.keys())
def test_rn804_checker_allows_code_without_output(source: str) -> None:
    assert _check(find_logging_or_print, source) == []


CONSTRUCTION = {
    "call": "from gradus.ports.anonymizer import AnonymizedText\nAnonymizedText(raw)",
    "module_attribute_call": "from gradus.ports import anonymizer\nanonymizer.AnonymizedText(raw)",
    "alias_import": "from gradus.ports.anonymizer import AnonymizedText as Safe",
    "relative_alias_import": "from ...ports.anonymizer import AnonymizedText as Safe",
    "assigned_alias": "from gradus.ports.anonymizer import AnonymizedText\nSafe = AnonymizedText",
    "annotated_alias": "from typing import TypeAlias\nSafe: TypeAlias = AnonymizedText\nSafe(raw)",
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
    "pydantic_base_model": (
        "from pydantic import BaseModel\nclass Request(BaseModel):\n    text: AnonymizedText"
    ),
    "pydantic_qualified_base_model": (
        "import pydantic\nclass Request(pydantic.BaseModel):\n    text: AnonymizedText"
    ),
    "pydantic_string_annotation": (
        "from pydantic import BaseModel\nclass Request(BaseModel):\n    text: 'AnonymizedText'"
    ),
    "pydantic_nested_annotation": (
        "from pydantic import BaseModel\nclass Request(BaseModel):\n    texts: list[AnonymizedText]"
    ),
    "pydantic_root_model": (
        "from pydantic import RootModel\nclass Texts(RootModel[list[AnonymizedText]]):\n    pass"
    ),
    "pydantic_root_model_field": (
        "import pydantic\nclass Texts(pydantic.RootModel):\n    root: AnonymizedText"
    ),
    "typed_dict": (
        "from typing import TypedDict\nclass Payload(TypedDict):\n    text: AnonymizedText"
    ),
    "typed_dict_extensions": (
        "import typing_extensions\n"
        "class Payload(typing_extensions.TypedDict):\n    text: AnonymizedText"
    ),
    "typed_dict_functional": "from typing import TypedDict\nTypedDict('P', {'t': AnonymizedText})",
    "pydantic_dataclass": (
        "from pydantic.dataclasses import dataclass\n"
        "@dataclass\nclass Request:\n    text: AnonymizedText"
    ),
    "pydantic_dataclass_called": (
        "import pydantic\n@pydantic.dataclasses.dataclass(frozen=True)\n"
        "class Request:\n    text: AnonymizedText"
    ),
    "pydantic_dataclass_top_level": (
        "from pydantic import dataclass\n@dataclass\nclass Request:\n    text: AnonymizedText"
    ),
    "type_adapter": "from pydantic import TypeAdapter\nTypeAdapter(AnonymizedText)",
    "type_adapter_on_alias": (
        "from pydantic import TypeAdapter\n"
        "from gradus.ports.anonymizer import AnonymizedText\n"
        "Texts = list[AnonymizedText]\nTypeAdapter(Texts).validate_python(raw)"
    ),
    "validate_call_next_to_it": (
        "import pydantic\n@pydantic.validate_call\ndef send(text: AnonymizedText) -> None: ..."
    ),
}

CONSTRUCTION_ALLOWED = {
    "import": "from gradus.ports.anonymizer import AnonymizedText",
    "parameter_annotation": "def send(text: AnonymizedText) -> None: ...",
    "return_annotation": "def last() -> AnonymizedText | None: ...",
    "nested_annotation": "def send(texts: list[AnonymizedText], *more: AnonymizedText): ...",
    "field_annotation": "class Request:\n    text: AnonymizedText",
    "stdlib_dataclass_field": (
        "from dataclasses import dataclass\n@dataclass\nclass Request:\n    text: AnonymizedText"
    ),
    "string_annotation": "def send(text: 'AnonymizedText') -> None: ...",
    "isinstance": "isinstance(value, AnonymizedText)",
    "isinstance_attribute": "isinstance(x, anonymizer.AnonymizedText)",
    "isinstance_tuple": "isinstance(value, (AnonymizedText, str))",
    "match_pattern": "match value:\n    case AnonymizedText(text=t):\n        pass",
    "type_statement": "type Texts = list[AnonymizedText]",
    "subscript_alias": "Texts = list[AnonymizedText]",
    "union_alias": "MaybeText = AnonymizedText | None",
    "attribute_read": "result.text.text",
    "docstring": '"""Only an AnonymizedText(...) reaches the LLM."""',
    "pydantic_model_without_it": (
        "from pydantic import BaseModel\nclass Answer(BaseModel):\n    x: str"
    ),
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
    "super_setattr_outside_override": (
        "class Use:\n    def run(self):\n        super().__setattr__('text', raw)"
    ),
    "super_setattr_in_plain_function": (
        "def __setattr__(self, name, value):\n    super().__setattr__(name, value)"
    ),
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
    "super_setattr_in_override": (
        "class Tracked:\n"
        "    def __setattr__(self, name, value):\n"
        "        super().__setattr__(name, value)"
    ),
    "str_replace": "text.replace('a', 'b')",
    "setattr_builtin": "setattr(options, 'flag', True)",
    "copy_copy": "import copy\ncopy.copy(value)",
}


@pytest.mark.parametrize("source", MUTATION.values(), ids=MUTATION.keys())
def test_rn205_checker_flags_each_replace_or_setattr(source: str) -> None:
    assert _check(find_anonymized_text_mutation, source)


@pytest.mark.parametrize("source", MUTATION_ALLOWED.values(), ids=MUTATION_ALLOWED.keys())
def test_rn205_checker_allows_the_frozen_idioms(source: str) -> None:
    assert _check(find_anonymized_text_mutation, source) == []


TOUCHES_ANONYMIZED_TEXT = {
    "names_it": "def send(text: AnonymizedText) -> None: ...",
    "imports_it": "from gradus.ports.anonymizer import AnonymizedText",
    "imports_from_port": "from gradus.ports.anonymizer import Anonymizer",
    "relative_import_from_port": "from ...ports.anonymizer import Anonymizer",
    "imports_port_module": "from gradus.ports import anonymizer",
    "relative_port_module": "from ...ports import anonymizer",
    "absolute_port_module": "import gradus.ports.anonymizer",
    "string_annotation": "def send(text: 'AnonymizedText') -> None: ...",
}

UNRELATED_TO_ANONYMIZED_TEXT = {
    "domain_like": "from dataclasses import replace\nreplace(gap, distance=0)",
    "other_port": "from gradus.ports.clock import Clock",
    "relative_other_port": "from ...ports import clock",
}


@pytest.mark.parametrize("source", TOUCHES_ANONYMIZED_TEXT.values(), ids=TOUCHES_ANONYMIZED_TEXT)
def test_rn205_mutation_scope_includes_modules_that_reach_the_port(source: str) -> None:
    assert _touches_anonymized_text(ast.parse(source), SNIPPET_PACKAGE)


@pytest.mark.parametrize(
    "source", UNRELATED_TO_ANONYMIZED_TEXT.values(), ids=UNRELATED_TO_ANONYMIZED_TEXT
)
def test_rn205_mutation_scope_skips_modules_without_the_port(source: str) -> None:
    assert not _touches_anonymized_text(ast.parse(source), SNIPPET_PACKAGE)


CONTEXT_USES = {
    "import_context": "from gradus.ports.anonymizer import AnonymizationContext",
    "import_result": "from gradus.ports.anonymizer import AnonymizationResult",
    "import_context_alias": "from gradus.ports.anonymizer import AnonymizationContext as C",
    "relative_import": "from ...ports.anonymizer import AnonymizationResult",
    "module_import": "import gradus.ports.anonymizer",
    "module_import_alias": "import gradus.ports.anonymizer as a",
    "module_from_import": "from gradus.ports import anonymizer",
    "relative_module_from_import": "from ...ports import anonymizer",
    "relative_module_alias": "from ...ports import anonymizer as port",
    "attribute": "x = anonymizer.AnonymizationContext",
    "annotation": "def save(context: AnonymizationContext) -> None: ...",
    "string_annotation": "def save(result: 'AnonymizationResult') -> None: ...",
    "getattr_by_name": "getattr(module, 'AnonymizationContext')",
    "star_import": "from gradus.ports.anonymizer import *",
    "relative_star_import": "from ...ports.anonymizer import *",
    "import_session_memory": "from gradus.use_cases.session_memory import SessionMemory",
    "session_memory_attribute": "x = session_memory.SessionMemory",
    "session_memory_annotation": "def save(memory: 'SessionMemory') -> None: ...",
    "session_memory_by_name": "getattr(module, 'SessionMemory')",
    "session_memory_star_import": "from gradus.use_cases.session_memory import *",
    "relative_session_memory_star_import": "from ...use_cases.session_memory import *",
    "import_prepared_message": "from gradus.use_cases.session_memory import PreparedMessage",
    "prepared_resume_annotation": "def save(result: 'PreparedResume') -> None: ...",
}

CONTEXT_ALLOWED = {
    "anonymized_text_import": "from gradus.ports.anonymizer import AnonymizedText",
    "relative_anonymized_text_import": "from ...ports.anonymizer import AnonymizedText",
    "anonymized_text_annotation": "def complete(text: AnonymizedText) -> str: ...",
    "failure_import": "from gradus.ports.anonymizer import AnonymizationFailure",
    "anonymized_message_annotation": "def complete(message: AnonymizedMessage) -> str: ...",
    "other_port_module": "from ...ports import clock",
    "docstring": '"""Never receives the AnonymizationContext (RN-803)."""',
}


@pytest.mark.parametrize("source", CONTEXT_USES.values(), ids=CONTEXT_USES.keys())
def test_rn803_checker_flags_each_use_of_context_or_result(source: str) -> None:
    assert _check(find_context_or_result, source)


@pytest.mark.parametrize("source", CONTEXT_ALLOWED.values(), ids=CONTEXT_ALLOWED.keys())
def test_rn803_checker_allows_the_anonymized_text_alone(source: str) -> None:
    assert _check(find_context_or_result, source) == []


PERSISTENCE_BANNED_USES = {
    "import_anonymized_text": "from gradus.ports.anonymizer import AnonymizedText",
    "relative_import_anonymized_text": "from ...ports.anonymizer import AnonymizedText as T",
    "import_message": "from gradus.use_cases.session_memory import AnonymizedMessage",
    "import_prepared_message": "from gradus.use_cases.session_memory import PreparedMessage",
    "attribute": "x = session_memory.AnonymizedMessage",
    "annotation": "def save(message: AnonymizedMessage) -> None: ...",
    "string_annotation": "def save(text: 'AnonymizedText') -> None: ...",
    "getattr_by_name": "getattr(module, 'PreparedMessage')",
    "star_import_session_memory": "from gradus.use_cases.session_memory import *",
    "star_import_anonymizer": "from ...ports.anonymizer import *",
}

PERSISTENCE_BANNED_ALLOWED = {
    "evidence": "from gradus.domain.models import Evidence",
    "plain_excerpt": "def save(excerpt: str, source_id: str) -> None: ...",
    "failure_import": "from gradus.ports.anonymizer import AnonymizationFailure",
    "docstring": '"""Never stores an AnonymizedMessage (RN-803)."""',
}


@pytest.mark.parametrize(
    "source", PERSISTENCE_BANNED_USES.values(), ids=PERSISTENCE_BANNED_USES.keys()
)
def test_rn803_checker_flags_each_message_type_in_persistence(source: str) -> None:
    assert _check(find_persistence_banned, source)


@pytest.mark.parametrize(
    "source", PERSISTENCE_BANNED_ALLOWED.values(), ids=PERSISTENCE_BANNED_ALLOWED.keys()
)
def test_rn803_checker_allows_plain_excerpts_in_persistence(source: str) -> None:
    assert _check(find_persistence_banned, source) == []


DATACLASS_DUMP_USES = {
    "attribute": "import dataclasses\ndataclasses.asdict(row)",
    "astuple_attribute": "import dataclasses\ndataclasses.astuple(row)",
    "module_alias": "import dataclasses as dc\ndc.asdict(row)",
    "from_import": "from dataclasses import asdict",
    "from_import_alias": "from dataclasses import astuple as t",
    "star_import": "from dataclasses import *",
    "getattr_by_name": "import dataclasses\ngetattr(dataclasses, 'asdict')(row)",
    "reference_without_call": "import dataclasses\ndump = dataclasses.asdict",
}

DATACLASS_DUMP_ALLOWED = {
    "dataclass_decorator": "from dataclasses import dataclass, field, fields",
    "fields": "import dataclasses\nnames = [f.name for f in dataclasses.fields(row)]",
    "own_method": "row.asdict()",
    "docstring": '"""Never dataclasses.asdict (RN-803)."""',
}


@pytest.mark.parametrize("source", DATACLASS_DUMP_USES.values(), ids=DATACLASS_DUMP_USES.keys())
def test_rn803_checker_flags_each_dataclass_dump(source: str) -> None:
    assert _check(find_dataclass_dump, source)


@pytest.mark.parametrize(
    "source", DATACLASS_DUMP_ALLOWED.values(), ids=DATACLASS_DUMP_ALLOWED.keys()
)
def test_rn803_checker_allows_other_dataclass_helpers(source: str) -> None:
    assert _check(find_dataclass_dump, source) == []


def test_rn208_guard_scans_nested_modules_and_skips_missing_folders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A module added deep in a scanned folder is checked; a folder not created yet has none."""
    nested = tmp_path / "gradus" / "adapters" / "reading" / "pdf"
    nested.mkdir(parents=True)
    (nested / "reader.py").write_text("open(path, 'w')\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "ROOT", tmp_path / "gradus")
    files = _python_files(["adapters/reading", "adapters/not_created_yet"])
    assert files == [nested / "reader.py"]
    assert _package_of(files[0]) == "gradus.adapters.reading.pdf"
    assert _report(files, find_disk_writes) == [
        "adapters/reading/pdf/reader.py:1: opens a file in write mode 'w'"
    ]


CHAINED_CLIENT_ERROR = {
    "bare": """
        try:
            send()
        except OSError:
            raise ClientError
        """,
    "call": """
        try:
            send()
        except OSError:
            raise ClientError()
        """,
    "from_error": """
        try:
            send()
        except OSError as error:
            raise ClientError from error
        """,
    "attribute": """
        try:
            send()
        except Exception:
            raise client.ClientError()
        """,
    "nested_block": """
        try:
            send()
        except Exception:
            if retry:
                raise ClientError
        """,
}

CLIENT_ERROR_ALLOWED = {
    "from_none": """
        try:
            send()
        except OSError:
            raise ClientError from None
        """,
    "after_the_block": """
        failed = False
        try:
            send()
        except OSError:
            failed = True
        if failed:
            raise ClientError
        """,
    "reraise": """
        try:
            send()
        except ClientError:
            raise
        """,
    "other_error": """
        try:
            send()
        except OSError:
            raise ValueError("no text")
        """,
    "function_in_handler": """
        try:
            send()
        except OSError:
            def later():
                raise ClientError
        """,
}


@pytest.mark.parametrize("source", CHAINED_CLIENT_ERROR.values(), ids=CHAINED_CLIENT_ERROR.keys())
def test_rn804_checker_flags_each_chained_client_error(source: str) -> None:
    assert _check(find_chained_client_error, source)


@pytest.mark.parametrize("source", CLIENT_ERROR_ALLOWED.values(), ids=CLIENT_ERROR_ALLOWED.keys())
def test_rn804_checker_allows_client_error_from_none_or_outside_except(source: str) -> None:
    assert not _check(find_chained_client_error, source)


CLIENT_REQUEST_USES = {
    "build_message": """
        from gradus.adapters.llm.client import Message, Role
        m = Message(Role.USER, text)
        """,
    "build_request": """
        from gradus.adapters.llm.client import ClientRequest
        r = ClientRequest(prompt_name="p", messages=m)
        """,
    "bare_name_in_llm_package": """
        r = ClientRequest(prompt_name="p", messages=m)
        """,
    "module_attribute": """
        from gradus.adapters.llm import client
        m = client.Message(role, text)
        """,
    "relative_import": """
        from .client import Message
        m = Message(role, text)
        """,
    "import_alias": """
        from gradus.adapters.llm.client import ClientRequest as Request
        """,
    "rebinding": """
        from gradus.adapters.llm.client import Message
        build = Message
        """,
    "string_lookup": """
        from gradus.adapters.llm import client
        build = getattr(client, "ClientRequest")
        """,
    "request_key_import": """
        from gradus.adapters.llm.client import _REQUEST_KEY
        """,
    "request_key_attribute": """
        from gradus.adapters.llm import client
        key = client._REQUEST_KEY
        """,
    "request_key_by_name": """
        key = getattr(client, "_REQUEST_KEY")
        """,
    "build_prompt": """
        from gradus.adapters.llm.prompts import Prompt
        p = Prompt(name="n", version="n@v1", sha256=h, text=t, person_variables=s, variables=v)
        """,
    "build_rendered_prompt": """
        from gradus.adapters.llm import prompts
        r = prompts.RenderedPrompt(version="n@v1", sha256=h, text=t)
        """,
    "prompt_alias": """
        from gradus.adapters.llm.prompts import Prompt as P
        """,
    "send": """
        def ask(client, request):
            return client.complete(request)
        """,
    "reference_to_complete": """
        send = client.complete
        """,
    "complete_by_name": """
        send = getattr(client, "complete")
        """,
    "forwarding_wrapper_outside_the_allow_list": """
        class Wrapper:
            def complete(self, request):
                return self._inner.complete(request)
        """,
    "wrapper_changes_the_request": """
        class Wrapper:
            def complete(self, request):
                return self._inner.complete(extend(request))
        """,
    "wrapper_rebinds_the_request": """
        class Wrapper:
            def complete(self, request):
                request = extend(request)
                return self._inner.complete(request)
        """,
    "wrapper_rebinds_with_walrus": """
        class Wrapper:
            def complete(self, request):
                if (request := extend(request)):
                    return self._inner.complete(request)
        """,
    "wrapper_rebinds_in_a_loop": """
        class Wrapper:
            def complete(self, request):
                for request in (extend(request),):
                    return self._inner.complete(request)
        """,
    "wrapper_rebinds_with_augmented_assignment": """
        class Wrapper:
            def complete(self, request):
                request += extra
                return self._inner.complete(request)
        """,
    "wrapper_rebinds_in_a_with": """
        class Wrapper:
            def complete(self, request):
                with extended(request) as request:
                    return self._inner.complete(request)
        """,
    "wrapper_rebinds_in_except": """
        class Wrapper:
            def complete(self, request):
                try:
                    fail()
                except Exception as request:
                    return self._inner.complete(request)
        """,
    "wrapper_default_argument": """
        class Wrapper:
            def complete(self, request=build()):
                return self._inner.complete(request)
        """,
    "send_outside_complete": """
        class Wrapper:
            def send(self, request):
                return self._inner.complete(request)
        """,
}

CLIENT_REQUEST_ALLOWED = {
    "annotations": """
        from gradus.adapters.llm.client import ClientRequest, Message
        from gradus.adapters.llm.prompts import Prompt
        def send(request: ClientRequest, prompt: Prompt) -> tuple[Message, ...]:
            return request.messages
        """,
    "type_check": """
        from gradus.adapters.llm.client import Message
        ok = all(isinstance(m, Message) for m in messages)
        """,
    "type_alias": """
        from gradus.adapters.llm.client import Message
        Messages = tuple[Message, ...]
        """,
    "defining_complete": """
        class Fake:
            def complete(self, request):
                return answer(request.prompt_name)
        """,
    "loading_a_prompt": """
        from gradus.adapters.llm.prompts import load_prompt, render
        rendered = render(load_prompt("n"), variables)
        """,
}


@pytest.mark.parametrize("source", CLIENT_REQUEST_USES.values(), ids=CLIENT_REQUEST_USES.keys())
def test_rn204_checker_flags_each_request_built_or_sent_outside_structured(source: str) -> None:
    assert _check(find_client_request_use, source)


@pytest.mark.parametrize(
    "source", CLIENT_REQUEST_ALLOWED.values(), ids=CLIENT_REQUEST_ALLOWED.keys()
)
def test_rn204_checker_allows_annotations_checks_and_loading(source: str) -> None:
    assert not _check(find_client_request_use, source)


def test_rn204_checker_allows_building_and_sending_only_where_permitted() -> None:
    tree = ast.parse(
        textwrap.dedent(
            """
            from gradus.adapters.llm.client import _REQUEST_KEY, ClientRequest, Message, Role
            def call(client, text):
                message = Message(Role.USER, text, key=_REQUEST_KEY)
                request = ClientRequest(messages=(message,), key=_REQUEST_KEY)
                return client.complete(request)
            """
        )
    )
    both = {"may_build_requests": True, "may_send": True}
    assert find_client_request_use(tree, SNIPPET_PACKAGE, **both) == []
    assert find_client_request_use(tree, SNIPPET_PACKAGE, may_build_requests=True)
    assert find_client_request_use(tree, SNIPPET_PACKAGE, may_send=True)
    assert find_client_request_use(tree, SNIPPET_PACKAGE, may_build_prompts=True, may_send=True)
    assert find_client_request_use(tree, SNIPPET_PACKAGE, may_name_key=True, may_send=True)


def test_rn204_checker_lets_the_key_owner_name_the_key_only() -> None:
    tree = ast.parse("_REQUEST_KEY = object()\nok = key is _REQUEST_KEY\n")
    assert find_client_request_use(tree, SNIPPET_PACKAGE, may_name_key=True) == []
    assert find_client_request_use(tree, SNIPPET_PACKAGE)


def test_rn204_checker_allows_building_prompts_only_in_the_prompts_module() -> None:
    tree = ast.parse("p = Prompt(name='n')\nr = RenderedPrompt(version='n@v1')\n")
    assert find_client_request_use(tree, SNIPPET_PACKAGE, may_build_prompts=True) == []
    assert find_client_request_use(tree, SNIPPET_PACKAGE, may_build_requests=True)


def test_rn204_checker_ignores_an_unrelated_message_outside_the_llm_adapter() -> None:
    """A `Message` that is not the client's, in another package, is not a client request."""
    tree = ast.parse("class Message:\n    pass\n\nm = Message()\n")
    assert find_client_request_use(tree, "gradus.domain") == []
    assert find_client_request_use(tree, SNIPPET_PACKAGE)


RECONSTRUCTION = {
    "init_again": "message.__init__(role, other_text, key=key)\n",
    "init_through_the_class": "Message.__init__(message, role, other_text)\n",
    "init_reference": "again = request.__init__\n",
    "new": "blank = object.__new__(ClientRequest)\n",
    "class_call": "copy = request.__class__(**fields)\n",
    "class_reference": "kind = request.__class__\n",
    "type_call": "copy = type(request)(**fields)\n",
}

RECONSTRUCTION_ALLOWED = {
    "super_init": "class E(Exception):\n    def __init__(self):\n        super().__init__()\n",
    "super_new": "class E(int):\n    def __new__(cls, v):\n        return super().__new__(cls)\n",
    "type_name": "name = type(value).__name__\n",
    "type_check": "same = type(value) is str\n",
}


@pytest.mark.parametrize("source", RECONSTRUCTION.values(), ids=RECONSTRUCTION.keys())
def test_rn204_checker_flags_each_rebuild_without_naming_the_type(source: str) -> None:
    assert _check(find_reconstruction, source)


@pytest.mark.parametrize(
    "source", RECONSTRUCTION_ALLOWED.values(), ids=RECONSTRUCTION_ALLOWED.keys()
)
def test_rn204_checker_allows_super_and_type_inspection(source: str) -> None:
    assert not _check(find_reconstruction, source)


@pytest.mark.parametrize(
    "source",
    [
        "from gradus.adapters.llm.client import ClientRequest\n",
        "def f(client: LLMClient) -> None: ...\n",
        "from gradus.adapters.llm.prompts import Prompt\n",
        "x = 'a Message goes out'\n",
    ],
)
def test_rn204_mutation_scope_includes_modules_naming_a_guarded_type(source: str) -> None:
    assert _names_guarded_type(ast.parse(source))


def test_rn204_mutation_check_flags_replace_and_setattr_on_a_request() -> None:
    source = textwrap.dedent(
        """
        import dataclasses
        from gradus.adapters.llm.client import ClientRequest
        def widen(request: ClientRequest):
            object.__setattr__(request, "messages", more)
            return dataclasses.replace(request, messages=more)
        """
    )
    tree = ast.parse(source)
    assert _names_guarded_type(tree)
    assert len(find_anonymized_text_mutation(tree, "gradus.evaluation")) == 2


def test_rn204_mutation_scope_skips_modules_without_a_guarded_type() -> None:
    assert not _names_guarded_type(ast.parse("def f(x):\n    return x + 1\n"))
