"""Reads one matrix file: YAML, schema, domain entity and content rules (RN-404, task 02.2).

A curated matrix lives in `dados/matrizes/<ID>/<version>.yaml`, one file per version, never
deleted (Q-02-3 (A), issue #3). `read_matrix_file` never raises because of the file's content:
every problem becomes a `MatrixFileError` with the file, the field path, a code and, for YAML
errors, the line. It returns the matrix only when there is no error at all.

The YAML is read with a subclass of `yaml.SafeLoader` that also refuses a repeated key and the
merge key `<<` (both would overwrite values without a word), and any failure of the YAML
constructors (an impossible date, `!!int abc`, deep nesting) becomes `invalid_yaml`.
"""

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from gradus.adapters.matrices.schema import VERSION_FORMAT, MatrixDocument, cross_field_errors
from gradus.domain.matrix import validate_matrix
from gradus.domain.models import Matrix
from gradus.ports.references import References


class ErrorLayer(StrEnum):
    """Where the error was found: in the file and its schema, or in the content (domain)."""

    SCHEMA = "SCHEMA"
    CONTENT = "CONTENT"


@dataclass(frozen=True, kw_only=True)
class MatrixFileError:
    """One problem of a matrix file, without any field value copied from it (RN-804).

    `file` is `<folder>/<file name>`. `path` uses the file's keys and the items' IDs (with the
    position in brackets when an ID repeats); a part that does not look like a key or an ID
    becomes `<key>`, so that free text in a key never reaches a log. Schema codes are Pydantic's
    error types (`missing`, `extra_forbidden`, `string_type`...) or this adapter's own
    (`blank_text`, `duplicate_id`...); content codes are `MatrixErrorCode` values.
    """

    file: str
    path: tuple[str, ...]
    code: str
    layer: ErrorLayer
    line: int | None = None


@dataclass(frozen=True, kw_only=True)
class MatrixFileResult:
    """The matrix, only when `errors` is empty."""

    matrix: Matrix | None
    errors: tuple[MatrixFileError, ...]


class _DuplicateKey(yaml.constructor.ConstructorError):
    pass


class _MergeKey(yaml.constructor.ConstructorError):
    pass


class _StrictSafeLoader(yaml.SafeLoader):
    """`yaml.SafeLoader` that refuses a repeated key and the merge key in a mapping."""


_MERGE_TAG = "tag:yaml.org,2002:merge"


def _construct_mapping(loader: yaml.SafeLoader, node: yaml.Node) -> dict[Any, Any]:
    if not isinstance(node, yaml.MappingNode):
        raise yaml.constructor.ConstructorError(None, None, "expected a mapping", node.start_mark)
    seen: list[Any] = []
    for key_node, _ in node.value:
        if key_node.tag == _MERGE_TAG:
            raise _MergeKey(None, None, "merge key", key_node.start_mark)
        key = loader.construct_object(key_node, deep=True)
        if key in seen:
            raise _DuplicateKey(None, None, "repeated key", key_node.start_mark)
        seen.append(key)
    return loader.construct_mapping(node, deep=True)


_StrictSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)

_CONSTRUCTOR_FAILURES = (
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


_SAFE_PART = re.compile(r"[A-Za-z0-9_.:\-]{1,64}(\[\d+\])?|\[key\]")


def _safe(part: str) -> str:
    return part if _SAFE_PART.fullmatch(part) else "<key>"


def _path(raw: Any, location: Sequence[int | str]) -> tuple[str, ...]:
    """The Pydantic location as a path, with list positions replaced by the item's ID."""
    parts: list[str] = []
    node: Any = raw
    for part in location:
        if isinstance(node, list) and isinstance(part, int) and 0 <= part < len(node):
            ids = Counter(
                item_id
                for item in node
                if isinstance(item, Mapping) and isinstance(item_id := item.get("id"), str)
            )
            node = node[part]
            item_id = node.get("id") if isinstance(node, Mapping) else None
            if not isinstance(item_id, str):
                parts.append(str(part))
            elif ids[item_id] > 1:
                parts.append(f"{item_id}[{part}]")
            else:
                parts.append(item_id)
        elif isinstance(node, Mapping) and part in node:
            key = next(key for key in node if key == part)
            node = node[part]
            # `yes:` is the key True, which equals 1: show it as a key, not as "1".
            parts.append("<key>" if isinstance(key, bool) else str(part))
        else:
            node = None
            parts.append(str(part))
    return tuple(parts)


def _label(path: Path) -> str:
    return f"{path.parent.name}/{path.name}"


def _load(path: Path) -> tuple[Any, MatrixFileError | None]:
    def error(code: str, line: int | None = None) -> MatrixFileError:
        return MatrixFileError(
            file=_label(path), path=(), code=code, layer=ErrorLayer.SCHEMA, line=line
        )

    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return None, error("not_utf8")
    try:
        return yaml.load(text, Loader=_StrictSafeLoader), None  # a SafeLoader subclass
    except _DuplicateKey as exc:
        return None, error("duplicate_key", _line(exc))
    except _MergeKey as exc:
        return None, error("merge_key", _line(exc))
    except yaml.YAMLError as exc:
        return None, error("invalid_yaml", _line(exc))
    except _CONSTRUCTOR_FAILURES:
        return None, error("invalid_yaml")


def read_matrix_file(
    path: Path,
    *,
    references: References,
    min_competencies: int,
    max_competencies: int,
) -> MatrixFileResult:
    """RN-404: the file's matrix and all of its errors.

    Order: file errors (encoding, YAML, not a mapping) stop the reading; then, in one pass, an
    `id` that differs from the folder name, a `version` that differs from the file name, the
    field errors and the cross-field errors; once the schema passes, every content error of
    `validate_matrix` (RN-403 and RN-404), in a second pass, because the content needs the
    built matrix. The competency limits come from `config.py`. `MissingLocalCopy` from
    `references` is not a matrix error and propagates.
    """
    label = _label(path)

    def errors_of(
        found: Sequence[tuple[Sequence[str], str]], layer: ErrorLayer
    ) -> MatrixFileResult:
        errors = tuple(
            MatrixFileError(
                file=label, path=tuple(_safe(part) for part in field), code=code, layer=layer
            )
            for field, code in found
        )
        return MatrixFileResult(matrix=None, errors=errors)

    raw, load_error = _load(path)
    if load_error is not None:
        return MatrixFileResult(matrix=None, errors=(load_error,))
    if not isinstance(raw, Mapping):
        return errors_of([((), "not_a_mapping")], ErrorLayer.SCHEMA)

    schema: list[tuple[Sequence[str], str]] = []
    # Compared only when well formed; otherwise the field error says it all.
    matrix_id, version = raw.get("id"), raw.get("version")
    if isinstance(matrix_id, str) and matrix_id.strip() and matrix_id != path.parent.name:
        schema.append((("id",), "id_differs_from_folder_name"))
    if isinstance(version, str) and VERSION_FORMAT.fullmatch(version) and version != path.stem:
        schema.append((("version",), "version_differs_from_file_name"))
    document: MatrixDocument | None = None
    try:
        document = MatrixDocument.model_validate(raw)
    except ValidationError as exc:
        for detail in exc.errors(include_url=False, include_input=False, include_context=False):
            schema.append((_path(raw, detail["loc"]), detail["type"]))
    schema.extend(cross_field_errors(raw))
    if schema or document is None:
        return errors_of(schema, ErrorLayer.SCHEMA)

    try:
        matrix = document.to_domain()
    except ValueError:
        return errors_of([((), "entity_refused")], ErrorLayer.SCHEMA)
    content = validate_matrix(
        matrix,
        min_competencies=min_competencies,
        max_competencies=max_competencies,
        reference_exists=references.exists,
        esco_skill_exists=references.esco_skill_exists,
    )
    if content:
        return errors_of([(error.path, error.code.value) for error in content], ErrorLayer.CONTENT)
    return MatrixFileResult(matrix=matrix, errors=())
