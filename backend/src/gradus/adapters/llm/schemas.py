"""Output schemas of the LLM calls (task 05.4; RN-306, RN-501, RN-509, RN-804).

Every LLM output is validated by a schema (CLAUDE.md "Stack"). Each schema is a `SchemaModel`:

- `extra="forbid"`: a field the schema does not declare is an invalid output, not data to carry
  along (the proposals have a closed list of fields, RN-209, RN-502);
- `strict=True`: no coercion (`"2"` is not a level);
- `frozen=True`: a validated output is not changed afterwards;
- `hide_input_in_errors=True` and a `repr` without values: the output may echo the person's
  anonymized text, so neither a validation error nor a `repr` shows it (RN-804).

A subclass cannot loosen any of this (05.4 privacy review): `require_closed_schema` checks the
final `model_config`, that `__repr__`, `__str__` and `__format__` are the base's, and that every
model nested in a field (inside `list`, `tuple`, `dict`, `Optional`, unions and so on) is a
`SchemaModel` too. It runs when a subclass is created and again in `call_with_schema`, which
catches a config changed after the class was created.

The concrete schemas of each call come with their prompts (tasks 05.6, 05.12 and stage 6). The
schemas hold only what the LLM proposes; the adapter converts them to the port's proposals, and
the domain decides (RN-502).
"""

import typing
from collections.abc import Iterator
from typing import Any, Final

from pydantic import BaseModel, ConfigDict

REQUIRED_CONFIG: Final = {
    "extra": "forbid",
    "strict": True,
    "frozen": True,
    "hide_input_in_errors": True,
}
"""The `model_config` entries no schema may change."""

_SILENT_METHODS: Final = ("__repr__", "__str__", "__format__")


class SchemaModel(BaseModel):
    """Base of every LLM output schema: closed, strict, frozen and silent (see the module)."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        hide_input_in_errors=True,
    )

    def __repr__(self) -> str:
        """RN-804: the schema's name and field names, never a value."""
        return f"{type(self).__name__}(fields={sorted(type(self).model_fields)})"

    __str__ = __repr__

    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: Any) -> None:
        """Refuses a subclass that loosens the base (fields only once they are resolved)."""
        super().__pydantic_init_subclass__(**kwargs)
        _check(cls, set(), fields=cls.__pydantic_complete__)


def require_closed_schema(schema: object) -> None:
    """RN-306 and RN-804: raises `TypeError` unless `schema` and every model nested in its
    fields are `SchemaModel` subclasses with the base's config and silent `repr`/`str`."""
    if (
        isinstance(schema, type)
        and issubclass(schema, SchemaModel)
        and not schema.__pydantic_complete__
    ):
        raise TypeError(f"{schema.__name__}: the schema has unresolved field types")
    _check(schema, set(), fields=True)


def _check(model: object, seen: set[type], *, fields: bool) -> None:
    if not isinstance(model, type) or not issubclass(model, SchemaModel):
        name = getattr(model, "__name__", type(model).__name__)
        raise TypeError(f"{name}: every LLM output schema must be a SchemaModel subclass")
    if model in seen:
        return
    seen.add(model)
    for key, value in REQUIRED_CONFIG.items():
        if model.model_config.get(key) != value:
            raise TypeError(f"{model.__name__}: model_config {key} must be {value!r}")
    for method in _SILENT_METHODS:
        if getattr(model, method) is not getattr(SchemaModel, method):
            raise TypeError(f"{model.__name__}: {method} must stay the base's (RN-804)")
    if fields:
        for info in model.model_fields.values():
            for nested in _models_in(info.annotation):
                _check(nested, seen, fields=True)


def _models_in(annotation: object) -> Iterator[type]:
    """Every pydantic model class inside a field's annotation, at any depth."""
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        yield annotation
        return
    for argument in typing.get_args(annotation):
        yield from _models_in(argument)
