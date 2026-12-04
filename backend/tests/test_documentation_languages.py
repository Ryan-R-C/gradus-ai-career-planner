"""The documents that exist in pt-BR and en-US (CLAUDE.md, "Convenções").

README, ADRs and glossary: `name.md` in English and `name.pt-BR.md` in Portuguese. The rules are
the exception: `docs/regras-de-negocio.md` is the source and `docs/business-rules.md` its
translation. Each version links to the other at the top, so a reader lands on the right one.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PAIRS = [
    (ROOT / "README.md", ROOT / "README.pt-BR.md"),
    (ROOT / "docs" / "glossary.md", ROOT / "docs" / "glossary.pt-BR.md"),
    (ROOT / "docs" / "business-rules.md", ROOT / "docs" / "regras-de-negocio.md"),
    *(
        (english, english.with_name(english.name.replace(".md", ".pt-BR.md")))
        for english in sorted((ROOT / "docs" / "adr").glob("*.md"))
        if not english.name.endswith(".pt-BR.md")
    ),
]


def _ids(pairs: list[tuple[Path, Path]]) -> list[str]:
    return [english.relative_to(ROOT).as_posix() for english, _ in pairs]


def test_every_adr_in_portuguese_has_an_english_version() -> None:
    portuguese = sorted((ROOT / "docs" / "adr").glob("*.pt-BR.md"))
    assert portuguese
    for path in portuguese:
        english = path.with_name(path.name.replace(".pt-BR.md", ".md"))
        assert english.is_file(), f"{path.name} has no English version {english.name}"


@pytest.mark.parametrize(("english", "portuguese"), PAIRS, ids=_ids(PAIRS))
def test_both_versions_exist_and_link_to_each_other_at_the_top(
    english: Path, portuguese: Path
) -> None:
    assert english.is_file(), f"{english.name} is missing"
    assert portuguese.is_file(), f"{portuguese.name} is missing"
    english_top = "\n".join(english.read_text(encoding="utf-8").splitlines()[:5])
    portuguese_top = "\n".join(portuguese.read_text(encoding="utf-8").splitlines()[:5])
    assert f"[Português]({portuguese.name})" in english_top
    if portuguese.name != "regras-de-negocio.md":  # the source is edited only by the author
        assert f"[English]({english.name})" in portuguese_top
