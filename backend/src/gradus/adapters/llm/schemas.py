"""Output schemas of the LLM calls (task 05.4; RN-306, RN-501, RN-509, RN-804).

Every LLM output is validated by a schema (CLAUDE.md "Stack"). Each schema is a `SchemaModel`:

- `extra="forbid"`: a field the schema does not declare is an invalid output, not data to carry
  along (the proposals have a closed list of fields, RN-209, RN-502);
- `strict=True`: no coercion (`"2"` is not a level);
- `frozen=True`: a validated output is not changed afterwards;
- `hide_input_in_errors=True` and a `repr` without values: the output may echo the person's
  anonymized text, so neither a validation error nor a `repr` shows it (RN-804).

The concrete schemas of each call come with their prompts (tasks 05.6, 05.12 and stage 6). The
schemas hold only what the LLM proposes; the adapter converts them to the port's proposals, and
the domain decides (RN-502).
"""

from pydantic import BaseModel, ConfigDict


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
