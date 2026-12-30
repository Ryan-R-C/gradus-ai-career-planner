"""What the readers of the lists of `data/` share (tasks 07.18 and 07.9).

`ListFileError` describes one problem of a file; `load_yaml` reads it with a `yaml.SafeLoader`
subclass that also refuses a repeated key and the merge key `<<`, and never raises because of the
file's content.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import yaml
from pydantic_core import PydanticCustomError


@dataclass(frozen=True, kw_only=True)
class ListFileError:
    """One problem of the file. `path` uses the file's keys, with positions in brackets."""

    file: str
    path: tuple[str, ...]
    code: str
    line: int | None = None

    def describe(self) -> str:
        where = ".".join(self.path) or "<file>"
        line = f" (line {self.line})" if self.line is not None else ""
        return f"{self.file}: {where}: {self.code}{line}"


def non_blank(value: str) -> str:
    """Pydantic validator: a text with something besides spaces."""
    if not value.strip():
        raise PydanticCustomError("blank_text", "text must not be blank")
    return value


def location(parts: Sequence[int | str]) -> tuple[str, ...]:
    """A Pydantic error location as a `ListFileError.path`."""
    return tuple(f"[{part}]" if isinstance(part, int) else str(part) for part in parts)


# ---------------------------------------------------------------- YAML


class _DuplicateKey(yaml.constructor.ConstructorError):
    pass


class _StrictSafeLoader(yaml.SafeLoader):
    """`yaml.SafeLoader` that refuses a repeated key and the merge key in a mapping."""


_MERGE_TAG: Final = "tag:yaml.org,2002:merge"


def _construct_mapping(loader: yaml.SafeLoader, node: yaml.Node) -> dict[Any, Any]:
    if not isinstance(node, yaml.MappingNode):
        raise yaml.constructor.ConstructorError(None, None, "expected a mapping", node.start_mark)
    seen: list[Any] = []
    for key_node, _ in node.value:
        if key_node.tag == _MERGE_TAG:
            raise _DuplicateKey(None, None, "merge key", key_node.start_mark)
        key = loader.construct_object(key_node, deep=True)
        if key in seen:
            raise _DuplicateKey(None, None, "repeated key", key_node.start_mark)
        seen.append(key)
    return loader.construct_mapping(node, deep=True)


_StrictSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)

_CONSTRUCTOR_FAILURES: Final = (
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    IndexError,
    OverflowError,
    RecursionError,
)
"""What PyYAML's safe constructors raise on content they cannot build."""


def _line(error: yaml.YAMLError) -> int | None:
    mark = getattr(error, "problem_mark", None) or getattr(error, "context_mark", None)
    return None if mark is None else int(mark.line) + 1


def load_yaml(path: Path) -> tuple[Any, ListFileError | None]:
    """The file's content, or the error that kept it from being read (then the content is None)."""

    def error(code: str, line: int | None = None) -> tuple[Any, ListFileError]:
        return None, ListFileError(file=path.name, path=(), code=code, line=line)

    try:
        text = path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        return error("missing_file")
    except UnicodeDecodeError:
        return error("not_utf8")
    try:
        return yaml.load(text, Loader=_StrictSafeLoader), None  # a SafeLoader subclass
    except _DuplicateKey as exc:
        return error("duplicate_key", _line(exc))
    except yaml.YAMLError as exc:
        return error("invalid_yaml", _line(exc))
    except _CONSTRUCTOR_FAILURES:
        return error("invalid_yaml")
