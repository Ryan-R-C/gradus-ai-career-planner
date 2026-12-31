"""Configurable parameters (docs/business-rules.md, section 13).

Each parameter enters here when the rule that uses it is implemented, with section 13's initial
value, overridable by an environment variable. Never hard-code these values in rule code.

A `Parameters` field is the English name of the section 13 parameter in lowercase, and the
environment variable is the same name in uppercase (e.g. `max_questions` and `MAX_QUESTIONS`).
docs/glossary.md maps each one to the name used in the rules. The domain does not import this
module: whoever composes the application reads `load_parameters(os.environ)` and passes each
value to the domain functions as a keyword argument. `tests/test_config.py` checks that the
initial values are the ones in the section 13 table.
"""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from types import MappingProxyType

from gradus.domain.models import Importance


class InvalidParameter(ValueError):
    """A parameter value outside the accepted format or range. The message carries the name."""

    def __init__(self, name: str, value: object, reason: str) -> None:
        super().__init__(f"{name}={value!r}: {reason}")
        self.name = name


def _initial_weights() -> Mapping[Importance, int]:
    return MappingProxyType(
        {Importance.ESSENTIAL: 3, Importance.IMPORTANT: 2, Importance.DESIRABLE: 1}
    )


_MAY_BE_ZERO = frozenset({"max_follow_ups"})
_FRACTIONS = frozenset({"min_language_confidence"})
"""Parameters that are a number from 0 to 1 instead of a positive integer."""


@dataclass(frozen=True, kw_only=True)
class Parameters:
    """Section 13 parameters used so far, with the document's initial values.

    The rule that uses each one is in the section 13 table; the ID is not repeated here because
    traceability counts every mention in `src/` as an implementation of the rule.
    """

    min_evidence_words_for_level: int = 6
    max_deadline_months: int = 60
    max_weekly_hours: int = 40
    max_questions: int = 15
    max_follow_ups: int = 1
    horizon_weeks: int = 13
    importance_weight: Mapping[Importance, int] = field(default_factory=_initial_weights)
    min_item_hours: int = 4
    max_concurrent_items: int = 2
    min_matrix_competencies: int = 8
    max_matrix_competencies: int = 15
    max_resume_adjustments: int = 8
    max_topics_per_gap: int = 3
    max_links_per_topic: int = 3
    search_cache_days: int = 30
    max_resume_pages: int = 6
    max_resume_characters: int = 30_000
    min_language_confidence: float = 0.8

    def __post_init__(self) -> None:
        for parameter in fields(self):
            value = getattr(self, parameter.name)
            name = parameter.name.upper()
            if parameter.name == "importance_weight":
                object.__setattr__(self, parameter.name, _validate_weights(name, value))
                continue
            if parameter.name in _FRACTIONS:
                if not _valid_fraction(value):
                    raise InvalidParameter(name, value, "must be a number from 0 to 1")
                object.__setattr__(self, parameter.name, float(value))
                continue
            minimum = 0 if parameter.name in _MAY_BE_ZERO else 1
            if not _valid_int(value, minimum):
                raise InvalidParameter(
                    name, value, f"must be an integer greater than or equal to {minimum}"
                )
        if self.min_matrix_competencies > self.max_matrix_competencies:
            raise InvalidParameter(
                "MAX_MATRIX_COMPETENCIES",
                self.max_matrix_competencies,
                "must be greater than or equal to MIN_MATRIX_COMPETENCIES "
                f"({self.min_matrix_competencies})",
            )


def _valid_int(value: object, minimum: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


def _valid_fraction(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    return not math.isnan(value) and 0.0 <= value <= 1.0


def _validate_weights(name: str, weights: object) -> Mapping[Importance, int]:
    """Checks the weights and returns an immutable copy keyed by `Importance`."""
    if not isinstance(weights, Mapping):
        raise InvalidParameter(name, weights, "must be one weight for each importance")
    try:
        normalized = {Importance(key): weight for key, weight in weights.items()}
    except ValueError:
        raise InvalidParameter(name, weights, "has an importance that does not exist") from None
    if len(normalized) != len(weights) or set(normalized) != set(Importance):
        raise InvalidParameter(name, weights, "must have one weight for each importance")
    if not all(_valid_int(weight, 1) for weight in normalized.values()):
        raise InvalidParameter(name, weights, "each weight must be an integer greater than zero")
    return MappingProxyType(normalized)


_INTEGER = re.compile(r"-?[0-9]{1,9}")
_SURROUNDING_SPACES = " \t\r\n"


def _read_int(name: str, text: str) -> int:
    """ASCII digits only, up to 9: `int()` would accept "1_5" and digits from other scripts."""
    clean = text.strip(_SURROUNDING_SPACES)
    if not _INTEGER.fullmatch(clean):
        raise InvalidParameter(name, text, "is not an integer")
    return int(clean)


_DECIMAL = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,9})?")


def _read_fraction(name: str, text: str) -> float:
    """ASCII digits with an optional decimal point ("0.8", "1"); no sign, exponent or comma."""
    clean = text.strip(_SURROUNDING_SPACES)
    if not _DECIMAL.fullmatch(clean):
        raise InvalidParameter(name, text, "is not a decimal number such as 0.8")
    return float(clean)


def _read_weights(name: str, text: str) -> Mapping[Importance, int]:
    """Format `ESSENTIAL=3,IMPORTANT=2,DESIRABLE=1`, with the `Importance` names."""
    weights: dict[Importance, int] = {}
    for item in text.split(","):
        key, separator, value = item.partition("=")
        key = key.strip()
        if not separator or key not in Importance.__members__:
            raise InvalidParameter(name, text, "use the format ESSENTIAL=3,IMPORTANT=2,DESIRABLE=1")
        importance = Importance[key]
        if importance in weights:
            raise InvalidParameter(name, text, f"{key} appears more than once")
        weights[importance] = _read_int(name, value)
    return weights


def load_parameters(environment: Mapping[str, str]) -> Parameters:
    """Reads the parameters from the environment (uppercase name); missing ones keep the default.

    An invalid value raises `InvalidParameter` with the parameter's name, so the application does
    not start with a wrong parameter.
    """
    values: dict[str, object] = {}
    for parameter in fields(Parameters):
        name = parameter.name.upper()
        if name not in environment:
            continue
        text = environment[name]
        if parameter.name == "importance_weight":
            values[parameter.name] = _read_weights(name, text)
        elif parameter.name in _FRACTIONS:
            values[parameter.name] = _read_fraction(name, text)
        else:
            values[parameter.name] = _read_int(name, text)
    return Parameters(**values)  # type: ignore[arg-type]
