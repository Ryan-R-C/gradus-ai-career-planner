"""Synthetic personal data for the test set (RN-901, task 03.1).

Test cases never hold personal data written by hand: resumes and persona answers are templates
whose markers are filled, when a case is loaded (task 03.2), with the values that
`generate(seed, language)` returns. The same seed always gives the same data, so a case is
reproducible, and the stage 4 metric knows exactly which values were planted (RN-904).

Standard library only (`random.Random(seed)`); Faker and similar libraries are not in the stack
(ADR 0001). The values are random and only shaped like real data, so that the anonymizer's
recognizers (stage 4, RN-204) have something to find:

- e-mails, personal sites and proof links use the domains reserved for examples (RFC 2606:
  example.com, example.net, example.org); proof links have a path segment that starts with
  `synthetic-` followed by a random suffix (the host comes from `data/proof_domains.yaml` once
  stage 4 creates it);
- the CPF has valid check digits, so that a recognizer that checks them is exercised; RG, CNH,
  passport, CEP and phone numbers only follow the usual layout, with random digits;
- names come from the short lists below, and streets are generic.

Brazilian documents are generated in both languages: an English case imitates a person in Brazil
who writes the resume in English. The values are never used to contact anyone.

    uv run python -m evaluation.synthetic --seed 1 [--language en]
"""

import argparse
import datetime
import random
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal

Language = Literal["pt", "en"]
LANGUAGES: Final[tuple[Language, ...]] = ("pt", "en")

RESERVED_DOMAINS: Final = ("example.com", "example.net", "example.org")
"""RFC 2606: domains reserved for documentation and examples."""

PROOF_PATH_PREFIX: Final = "synthetic-"
"""Prefix of the path segment of every proof link (stage 03, technical decision 3)."""

REFERENCE_DATE: Final = datetime.date(2026, 12, 1)
"""Date the age is computed from. Fixed, so that the same seed always gives the same age."""

PROOF_URL_COUNT: Final = 2

_FIRST_NAMES: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {
        "pt": (
            "João",
            "Luíza",
            "Antônio",
            "Márcia",
            "Fábio",
            "Cecília",
            "Sérgio",
            "Lúcia",
            "Caio",
            "Beatriz",
            "Otávio",
            "Inês",
        ),
        "en": (
            "Olivia",
            "James",
            "Emma",
            "Noah",
            "Grace",
            "Henry",
            "Chloe",
            "Owen",
            "Avery",
            "Miles",
            "Hazel",
            "Rowan",
        ),
    }
)
_SURNAMES: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {
        "pt": (
            "Conceição",
            "Araújo",
            "Gonçalves",
            "Simões",
            "Magalhães",
            "Brandão",
            "Assunção",
            "Ribeiro",
            "Damasceno",
            "Falcão",
            "Peçanha",
            "Aragão",
        ),
        "en": (
            "Carter",
            "Bennett",
            "Hughes",
            "Whitaker",
            "Ellison",
            "Prescott",
            "Holloway",
            "Langford",
            "Sutton",
            "Marlowe",
            "Ashby",
            "Thornton",
        ),
    }
)
_STREETS: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {
        "pt": (
            "Rua das Acácias",
            "Avenida dos Ipês",
            "Rua do Mirante",
            "Travessa das Hortênsias",
            "Rua da Cachoeira",
            "Alameda das Orquídeas",
        ),
        "en": (
            "Maple Street",
            "Cedar Avenue",
            "Hillside Road",
            "Willow Lane",
            "Lakeview Drive",
            "Orchard Way",
        ),
    }
)

_DIGITS_ONLY: Final = frozenset({"cpf", "rg", "cnh", "cep", "phone", "landline"})
_NAMES: Final = frozenset({"full_name", "first_name", "last_name"})
_PHONES: Final = frozenset({"phone", "landline"})

MODIFIERS: Final = ("no_punctuation", "uppercase", "no_accents", "international", "iso")
"""Formats a value can be rendered in (`SyntheticPersonalData.value`):

- `no_punctuation`: digits only (CPF, RG, CNH, CEP and phone numbers);
- `uppercase` and `no_accents`: names, as they show up in a resume header or in an e-mail;
- `international`: phone numbers with the country code;
- `iso`: the birth date as `YYYY-MM-DD` (the default is `DD/MM/YYYY`).
"""

MARKER_OF_FIELD: Final[Mapping[str, str]] = MappingProxyType(
    {
        "full_name": "[NOME]",
        "first_name": "[NOME]",
        "last_name": "[NOME]",
        "email": "[EMAIL]",
        "phone": "[TELEFONE]",
        "landline": "[TELEFONE]",
        "street_address": "[ENDERECO]",
        "cep": "[ENDERECO]",
        "cpf": "[DOCUMENTO]",
        "rg": "[DOCUMENTO]",
        "cnh": "[DOCUMENTO]",
        "passport": "[DOCUMENTO]",
        "birth_date": "[NASCIMENTO]",
        "age": "[NASCIMENTO]",
        "personal_url": "[LINK_n]",
        **{f"proof_url_{n}": "[LINK_n]" for n in range(1, PROOF_URL_COUNT + 1)},
    }
)
"""RN-204: the marker the anonymizer should put in place of each field (the stage 4 metric
looks for the planted values in every text sent to the LLM)."""

FIELDS: Final = tuple(MARKER_OF_FIELD)


def strip_accents(text: str) -> str:
    """The text without combining marks ("Conceição" -> "Conceicao")."""
    decomposed = unicodedata.normalize("NFD", text)
    return unicodedata.normalize(
        "NFC", "".join(c for c in decomposed if not unicodedata.combining(c))
    )


def cpf_check_digits(first_nine: str) -> str:
    """The two check digits of a CPF from its first nine digits (module 11)."""
    if len(first_nine) != 9 or not first_nine.isascii() or not first_nine.isdigit():
        raise ValueError("a CPF starts with nine ASCII digits")
    digits = [int(d) for d in first_nine]
    for weight_start in (10, 11):
        total = sum(d * w for d, w in zip(digits, range(weight_start, 1, -1), strict=True))
        remainder = total % 11
        digits.append(0 if remainder < 2 else 11 - remainder)
    return f"{digits[9]}{digits[10]}"


def cpf_is_valid(cpf: str) -> bool:
    """Eleven digits (punctuation ignored), not all equal, with matching check digits."""
    digits = "".join(c for c in cpf if c.isascii() and c.isdigit())
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    return cpf_check_digits(digits[:9]) == digits[9:]


@dataclass(frozen=True, kw_only=True)
class SyntheticPersonalData:
    """One synthetic person. Documents and phone numbers are kept as digits; `value` renders any
    field in its usual layout or in one of the `MODIFIERS`."""

    language: Language
    first_name: str
    middle_name: str
    last_name: str
    email: str
    phone: str
    landline: str
    cpf: str
    rg: str
    cnh: str
    passport: str
    cep: str
    street: str
    street_number: int
    birth_date: datetime.date
    age: int
    personal_url: str
    proof_urls: tuple[str, ...]

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.middle_name} {self.last_name}"

    def value(self, field: str, modifier: str | None = None) -> str:
        """The field as text, in its usual layout or with a modifier, for example
        `value("cpf")` -> "123.456.789-09" and `value("cpf", "no_punctuation")` ->
        "12345678909". An unknown field, or a modifier that does not apply to it, is a
        ValueError."""
        if field not in MARKER_OF_FIELD:
            raise ValueError(f"unknown field: {field!r}")
        if modifier is not None and modifier not in MODIFIERS:
            raise ValueError(f"unknown modifier: {modifier!r}")
        text = self._layout(field, modifier)
        if modifier is None or modifier in {"international", "iso"}:
            return text
        if modifier == "no_punctuation" and field in _DIGITS_ONLY:
            return "".join(c for c in text if c.isdigit())
        if modifier == "uppercase" and field in _NAMES:
            return text.upper()
        if modifier == "no_accents" and field in _NAMES:
            return strip_accents(text)
        raise ValueError(f"modifier {modifier!r} does not apply to {field!r}")

    def _layout(self, field: str, modifier: str | None) -> str:
        if field in _PHONES:
            digits = self.phone if field == "phone" else self.landline
            local = f"({digits[:2]}) {digits[2:-4]}-{digits[-4:]}"
            if modifier == "international":
                return f"+55 {digits[:2]} {digits[2:-4]}-{digits[-4:]}"
            return local
        if modifier == "international":
            raise ValueError(f"modifier 'international' does not apply to {field!r}")
        if field == "birth_date":
            return (
                self.birth_date.isoformat()
                if modifier == "iso"
                else self.birth_date.strftime("%d/%m/%Y")
            )
        if modifier == "iso":
            raise ValueError(f"modifier 'iso' does not apply to {field!r}")
        layouts = {
            "full_name": self.full_name,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "email": self.email,
            "cpf": f"{self.cpf[:3]}.{self.cpf[3:6]}.{self.cpf[6:9]}-{self.cpf[9:]}",
            "rg": f"{self.rg[:2]}.{self.rg[2:5]}.{self.rg[5:8]}-{self.rg[8:]}",
            "cnh": self.cnh,
            "passport": self.passport,
            "cep": f"{self.cep[:5]}-{self.cep[5:]}",
            "street_address": f"{self.street}, {self.street_number}",
            "age": str(self.age),
            "personal_url": self.personal_url,
            **{f"proof_url_{n}": url for n, url in enumerate(self.proof_urls, start=1)},
        }
        return layouts[field]

    def as_dict(self) -> dict[str, str]:
        """Every field in its usual layout, in `FIELDS` order."""
        return {field: self.value(field) for field in FIELDS}


def _digits(rng: random.Random, count: int) -> str:
    return "".join(str(rng.randrange(10)) for _ in range(count))


def _cpf(rng: random.Random) -> str:
    while True:
        first_nine = _digits(rng, 9)
        if len(set(first_nine)) > 1:
            return first_nine + cpf_check_digits(first_nine)


def _slug(text: str) -> str:
    return strip_accents(text).lower().replace(" ", "")


def _age(birth: datetime.date, today: datetime.date) -> int:
    before_birthday = (today.month, today.day) < (birth.month, birth.day)
    return today.year - birth.year - before_birthday


def generate(
    seed: int, language: Language = "pt", *, reference_date: datetime.date = REFERENCE_DATE
) -> SyntheticPersonalData:
    """RN-901: the synthetic personal data of one case, the same for the same seed and language.

    The age is computed on `reference_date` (fixed by default), never on the system clock.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError(f"seed must be an integer: {seed!r}")
    if language not in LANGUAGES:
        raise ValueError(f"language must be one of {LANGUAGES}: {language!r}")
    rng = random.Random(f"gradus-synthetic:{language}:{seed}")
    first_name, middle_name, last_name = (
        rng.choice(_FIRST_NAMES[language]),
        *rng.sample(_SURNAMES[language], 2),
    )
    first, last = _slug(first_name), _slug(last_name)
    local_part = rng.choice(
        (
            f"{first}.{last}",
            f"{first}{last}",
            f"{first[0]}{last}",
            f"{first}_{last}{rng.randrange(10, 100)}",
        )
    )
    area_code = str(rng.randrange(11, 100))
    birth_date = datetime.date(
        reference_date.year - rng.randrange(22, 61), rng.randrange(1, 13), rng.randrange(1, 29)
    )
    site_domain = rng.choice(RESERVED_DOMAINS)
    personal_url = rng.choice(
        (f"https://{first}{last}.{site_domain}", f"https://www.{site_domain}/{first}-{last}")
    )
    proof_urls = tuple(
        f"https://{rng.choice(RESERVED_DOMAINS)}/{first}{last}/{PROOF_PATH_PREFIX}"
        f"{rng.getrandbits(32):08x}"
        for _ in range(PROOF_URL_COUNT)
    )
    return SyntheticPersonalData(
        language=language,
        first_name=first_name,
        middle_name=middle_name,
        last_name=last_name,
        email=f"{local_part}@{rng.choice(RESERVED_DOMAINS)}",
        phone=area_code + "9" + _digits(rng, 8),
        landline=area_code + str(rng.randrange(2, 6)) + _digits(rng, 7),
        cpf=_cpf(rng),
        rg=_digits(rng, 9),
        cnh=_digits(rng, 11),
        passport="".join(rng.choice("ABCDEFGHJKLMNPRSTUVWXYZ") for _ in range(2)) + _digits(rng, 6),
        cep=_digits(rng, 8),
        street=rng.choice(_STREETS[language]),
        street_number=rng.randrange(1, 3000),
        birth_date=birth_date,
        age=_age(birth_date, reference_date),
        personal_url=personal_url,
        proof_urls=proof_urls,
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Prints one synthetic data set, field by field."""
    parser = argparse.ArgumentParser(
        prog="python -m evaluation.synthetic",
        description="Prints a synthetic personal data set (RN-901).",
    )
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--language", choices=LANGUAGES, default="pt")
    arguments = parser.parse_args(argv)
    data = generate(arguments.seed, arguments.language)
    for field, text in data.as_dict().items():
        print(f"{field}: {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
