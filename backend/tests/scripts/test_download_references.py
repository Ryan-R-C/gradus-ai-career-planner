"""download_references.py script: subsetting and writing the local copies (RN-405; task 02.4).

Formats follow ADR 0003 (task 02.3's PR). CBO: CSV with `;` and the header `CODIGO;TITULO`, in
UTF-8 or Windows-1252. ESCO: the literal columns have not been confirmed, so the reader takes a
mapping; the fixtures' one is fictitious. Every fixture identifier is visibly fictitious (codes
9999xx, .invalid domain). Nothing here uses the network, and the conftest makes sure nothing
writes to data/references/.
"""

import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import scripts.download_references as script
from scripts.download_references import ReferencesError, generate_references, main

FIXTURES = Path(__file__).parent / "fixtures"
CBO = FIXTURES / "cbo"
ESCO = FIXTURES / "esco"
MAPPING_FILE = FIXTURES / "fictitious_esco_mapping.json"
MAPPING = json.loads(MAPPING_FILE.read_text(encoding="utf-8"))
SCRIPT = Path(__file__).parents[2] / "scripts" / "download_references.py"
DATE = "2026-12-02"
U = "http://example.invalid/esco"


def _generate(output: Path, **extra: object) -> dict[str, bytes]:
    arguments: dict[str, object] = {
        "output": output,
        "collected_on": DATE,
        "cbo_source": CBO,
        "esco_dir": ESCO,
        "esco_version": "v0.0.0-fictitious",
        "esco_mapping": MAPPING,
    }
    arguments.update(extra)
    return generate_references(**arguments)  # type: ignore[arg-type]


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _header(path: Path) -> list[str]:
    with path.open(encoding="utf-8", newline="") as file:
        return next(csv.reader(file))


def _files(directory: Path) -> dict[str, bytes]:
    if not directory.exists():
        return {}
    return {
        str(p.relative_to(directory)): p.read_bytes()
        for p in sorted(directory.rglob("*"))
        if p.is_file()
    }


def _copy(source: Path, target: Path) -> Path:
    shutil.copytree(source, target)
    return target


def _mapping(**changes: object) -> dict[str, object]:
    mapping = json.loads(json.dumps(MAPPING))
    for path, value in changes.items():
        target = mapping
        *parents, key = path.split("__")
        for parent in parents:
            target = target[parent]
        target[key] = value
    return mapping


def _replace_text(path: Path, old: str, new: str) -> None:
    path.write_text(path.read_text(encoding="utf-8").replace(old, new, 1), encoding="utf-8")


# ------------------------------------------------------------------------- subset and order


def test_rn405_keeps_only_the_expected_fields(tmp_path: Path) -> None:
    _generate(tmp_path)
    for name in ("occupations", "synonyms", "families"):
        assert _header(tmp_path / "cbo" / f"{name}.csv") == ["code", "title"]
    for language in ("pt", "en"):
        assert _header(tmp_path / "esco" / f"occupations_{language}.csv") == [
            "uri",
            "isco_code",
            "label",
            "alt_labels",
            "definition",
        ]
        assert _header(tmp_path / "esco" / f"skills_{language}.csv") == [
            "uri",
            "label",
            "alt_labels",
            "definition",
        ]
    assert _header(tmp_path / "esco" / "occupation_skill.csv") == [
        "occupation_uri",
        "skill_uri",
        "relation_type",
    ]
    everything = b"".join(_files(tmp_path).values()).decode("utf-8")
    assert "must not reach the copy" not in everything  # a column outside the subset
    assert "Occupation" not in everything


def test_rn405_output_sorted_by_identifier(tmp_path: Path) -> None:
    _generate(tmp_path)
    occupations = _rows(tmp_path / "cbo" / "occupations.csv")
    assert [o["code"] for o in occupations] == ["999901", "999902", "999903"]
    synonyms = _rows(tmp_path / "cbo" / "synonyms.csv")
    assert [(s["code"], s["title"]) for s in synonyms] == [
        ("999901", "Sinônimo fictício A1"),
        ("999901", "Sinônimo fictício A2"),
        ("999902", "Sinônimo fictício B1"),
    ]
    for language in ("pt", "en"):
        esco = _rows(tmp_path / "esco" / f"occupations_{language}.csv")
        assert [o["uri"] for o in esco] == [f"{U}/occupation/fictitious-{n}" for n in (1, 2, 3)]
        skills = _rows(tmp_path / "esco" / f"skills_{language}.csv")
        assert [s["uri"] for s in skills] == [f"{U}/skill/fictitious-{x}" for x in "abc"]
    relations = _rows(tmp_path / "esco" / "occupation_skill.csv")
    assert [(r["occupation_uri"][-1], r["skill_uri"][-1]) for r in relations] == [
        ("1", "a"),
        ("1", "b"),
        ("2", "b"),
        ("3", "c"),
    ]


def test_rn405_output_deterministic_across_processes(tmp_path: Path) -> None:
    """Two runs with different hash seeds produce identical bytes."""
    for seed in ("1", "2"):
        subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--output",
                str(tmp_path / seed),
                "--collected-on",
                DATE,
                "--cbo-source",
                str(CBO),
                "--esco-dir",
                str(ESCO),
                "--esco-version",
                "v0",
                "--esco-mapping",
                str(MAPPING_FILE),
            ],
            check=True,
            capture_output=True,
            env={**os.environ, "PYTHONHASHSEED": seed},
        )
    assert _files(tmp_path / "1") == _files(tmp_path / "2")
    raw = (tmp_path / "1" / "cbo" / "occupations.csv").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")  # UTF-8 without BOM
    assert b"\r\n" not in raw


def test_rn405_generated_csv_reads_back_the_same(tmp_path: Path) -> None:
    _generate(tmp_path)
    [occupation] = [
        o
        for o in _rows(tmp_path / "esco" / "occupations_pt.csv")
        if o["uri"].endswith("fictitious-2")
    ]
    assert occupation["alt_labels"] == "fictícia 2\nsegunda ocupação"
    text = (tmp_path / "esco" / "occupations_pt.csv").read_text(encoding="utf-8")
    assert next(csv.reader(io.StringIO(text)))[0] == "uri"


def test_rn405_cbo_in_windows_1252_is_read_with_accents(tmp_path: Path) -> None:
    _generate(tmp_path)
    [family] = _rows(tmp_path / "cbo" / "families.csv")
    assert family == {"code": "9999", "title": "Família fictícia de teste"}
    metadata = json.loads((tmp_path / "cbo" / "metadata.json").read_text(encoding="utf-8"))
    encodings = {f["name"]: f["encoding"] for f in metadata["source_files"]}
    assert encodings == {
        "cbo2002-familia.csv": "cp1252",
        "cbo2002-ocupacao.csv": "utf-8",
        "cbo2002-sinonimo.csv": "utf-8",
    }


# -------------------------------------------------------------------------------- metadata


def test_rn405_metadata_records_source_version_collection_date_and_checksum(tmp_path: Path) -> None:
    _generate(tmp_path)
    for source, origin in (("cbo", CBO), ("esco", ESCO)):
        metadata = json.loads((tmp_path / source / "metadata.json").read_text(encoding="utf-8"))
        assert metadata["source"]
        assert metadata["version"]
        assert metadata["collected_on"] == DATE
        assert metadata["subset"] is True  # modified version, marked as such (ADR 0003)
        assert "do not edit" in metadata["notice"]
        source_names = {item["name"] for item in metadata["source_files"]}
        assert source_names == {p.name for p in origin.iterdir()}
        for item in metadata["source_files"]:
            content = (origin / item["name"]).read_bytes()
            assert item["sha256"] == hashlib.sha256(content).hexdigest()
        generated = {item["name"]: item for item in metadata["generated_files"]}
        in_directory = {p.name for p in (tmp_path / source).iterdir()} - {"metadata.json"}
        assert set(generated) == in_directory
        for name, item in generated.items():
            content = (tmp_path / source / name).read_bytes()
            assert item["sha256"] == hashlib.sha256(content).hexdigest()
            assert item["rows"] == len(_rows(tmp_path / source / name))
    esco = json.loads((tmp_path / "esco" / "metadata.json").read_text(encoding="utf-8"))
    assert esco["version"] == "v0.0.0-fictitious"
    assert esco["origin"] == f"CSV package downloaded by the author from {script.ESCO_PAGE}"


def test_rn405_local_origin_does_not_record_the_machine_path(tmp_path: Path) -> None:
    _generate(tmp_path)
    cbo = (tmp_path / "cbo" / "metadata.json").read_text(encoding="utf-8")
    esco = (tmp_path / "esco" / "metadata.json").read_text(encoding="utf-8")
    assert str(FIXTURES) not in cbo
    assert str(FIXTURES) not in esco
    assert json.loads(cbo)["origin"] == (
        f"local files downloaded by the author from {script.CBO_DOWNLOADS_PAGE}"
    )


def test_rn405_cbo_from_a_local_directory_records_cbo_mte_as_origin(tmp_path: Path) -> None:
    """#18 (2026-12-20): the author downloads the CBO from cbo.mte.gov.br by hand (task 02.13)."""
    _generate(tmp_path)
    metadata = json.loads((tmp_path / "cbo" / "metadata.json").read_text(encoding="utf-8"))
    assert "cbo.mte.gov.br/cbosite/pages/downloads.jsf" in metadata["origin"]
    assert "gov.br/trabalho-e-emprego" not in metadata["origin"]
    assert "gov.br/trabalho-e-emprego" not in metadata["source"]
    assert str(FIXTURES) not in metadata["origin"]


def test_rn405_url_origin_is_recorded(tmp_path: Path) -> None:
    requested: list[str] = []

    def fake_fetch(url: str) -> bytes:
        requested.append(url)
        return (CBO / url.rsplit("/", 1)[1]).read_bytes()

    _generate(tmp_path, esco_dir=None, cbo_source=script.CBO_BASE_URL, fetch_url=fake_fetch)
    assert requested == [script.CBO_BASE_URL + name for name, *_ in script.CBO_FILES]
    metadata = json.loads((tmp_path / "cbo" / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["origin"] == script.CBO_BASE_URL


@pytest.mark.parametrize(
    "date", ["20261202", "2026-W49-3", "2026-13-01", "02/12/2026", "2026-12-2", "yesterday"]
)
def test_rn405_collection_date_outside_the_format_fails(tmp_path: Path, date: str) -> None:
    with pytest.raises(ReferencesError, match="RN-405"):
        _generate(tmp_path / "output", collected_on=date)
    assert not (tmp_path / "output").exists()


# --------------------------------------------------------------- failing without writing


@pytest.mark.parametrize(
    ("file", "content"),
    [
        ("cbo2002-ocupacao.csv", "CODIGO;NOME\n999901;Ocupação fictícia\n"),  # another header
        ("cbo2002-sinonimo.csv", "CODIGO\n999901\n"),
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n999901\n"),  # a row without the title
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n999901;Título;a mais\n"),
    ],
)
def test_rn405_input_with_a_missing_column_fails_without_writing_anything(
    tmp_path: Path, file: str, content: str
) -> None:
    cbo = _copy(CBO, tmp_path / "cbo_input")
    (cbo / file).write_text(content, encoding="utf-8")
    output = tmp_path / "output"
    with pytest.raises(ReferencesError, match="RN-405"):
        _generate(output, cbo_source=cbo)
    assert _files(output) == {}  # not even ESCO, which was correct


@pytest.mark.parametrize(
    ("file", "content"),
    [
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n99990;Código com 5 dígitos\n"),
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n9999011;Código com 7 dígitos\n"),
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n99990\N{ARABIC-INDIC DIGIT ONE};Não ASCII\n"),
        ("cbo2002-familia.csv", "CODIGO;TITULO\n999;Família com 3 dígitos\n"),
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n999901;A\n999901;B\n"),  # repeated code
        ("cbo2002-familia.csv", "CODIGO;TITULO\n9999;\n"),  # no title
        ("cbo2002-ocupacao.csv", "CODIGO;TITULO\n"),  # no records
    ],
)
def test_rn405_invalid_or_repeated_code_fails_without_writing_anything(
    tmp_path: Path, file: str, content: str
) -> None:
    cbo = _copy(CBO, tmp_path / "cbo_input")
    (cbo / file).write_text(content, encoding="utf-8")
    with pytest.raises(ReferencesError, match="RN-405"):
        _generate(tmp_path / "output", cbo_source=cbo)
    assert _files(tmp_path / "output") == {}


def test_rn405_synonym_may_repeat_the_code(tmp_path: Path) -> None:
    _generate(tmp_path, esco_dir=None)
    codes = [s["code"] for s in _rows(tmp_path / "cbo" / "synonyms.csv")]
    assert codes.count("999901") == 2


def test_rn405_windows_1252_with_a_control_character_is_refused(tmp_path: Path) -> None:
    cbo = _copy(CBO, tmp_path / "cbo_input")
    # 0x81 does not exist in Windows-1252; in Latin-1 it would become a C1 control character.
    (cbo / "cbo2002-familia.csv").write_bytes(b"CODIGO;TITULO\n9999;Fam\x81lia\n")
    with pytest.raises(ReferencesError, match="Windows-1252"):
        _generate(tmp_path / "output", cbo_source=cbo, esco_dir=None)


def test_rn405_windows_1252_with_dash_and_curly_quotes(tmp_path: Path) -> None:
    title = "Família \N{EN DASH} \N{LEFT DOUBLE QUOTATION MARK}teste\N{RIGHT DOUBLE QUOTATION MARK}"
    cbo = _copy(CBO, tmp_path / "cbo_input")
    (cbo / "cbo2002-familia.csv").write_bytes(f"CODIGO;TITULO\n9999;{title}\n".encode("cp1252"))
    _generate(tmp_path / "output", cbo_source=cbo, esco_dir=None)
    [family] = _rows(tmp_path / "output" / "cbo" / "families.csv")
    assert family["title"] == title


@pytest.mark.parametrize(
    ("files", "old", "new", "message"),
    [
        (["fictitious_skills_pt.csv"], f"{U}/skill/fictitious-a", "", "without a URI"),
        (
            ["fictitious_occupations_en.csv"],
            f"{U}/occupation/fictitious-2",
            f"{U}/occupation/fictitious-1",
            "repeats",
        ),
        (
            ["fictitious_relations_en.csv"],
            "fictitious-type-2",
            "translated-type",
            "differs between the languages",
        ),
        (
            ["fictitious_relations_pt.csv", "fictitious_relations_en.csv"],
            f"fictitious-type-2,{U}/skill/fictitious-a",  # (1, a) becomes (1, b), which exists
            f"fictitious-type-2,{U}/skill/fictitious-b",
            "pair",
        ),
    ],
)
def test_rn405_malformed_esco_fails_without_writing_anything(
    tmp_path: Path, files: list[str], old: str, new: str, message: str
) -> None:
    esco = _copy(ESCO, tmp_path / "esco_input")
    for file in files:
        _replace_text(esco / file, old, new)
    with pytest.raises(ReferencesError, match=message):
        _generate(tmp_path / "output", esco_dir=esco)
    assert _files(tmp_path / "output") == {}


def test_rn405_missing_esco_column_fails_without_writing_anything(tmp_path: Path) -> None:
    mapping = _mapping(columns__skills__definition="COL_THAT_DOES_NOT_EXIST")
    with pytest.raises(ReferencesError, match="COL_THAT_DOES_NOT_EXIST"):
        _generate(tmp_path / "output", esco_mapping=mapping)
    assert _files(tmp_path / "output") == {}


def test_rn405_unknown_key_in_the_esco_mapping_fails(tmp_path: Path) -> None:
    mapping = _mapping(columns__occupations__alt_label="COL_ALT_LABELS")
    with pytest.raises(ReferencesError, match=r"unknown keys \['alt_label'\]"):
        _generate(tmp_path / "output", esco_mapping=mapping)


def test_rn405_esco_without_a_column_mapping_fails(tmp_path: Path) -> None:
    with pytest.raises(ReferencesError, match="have not been confirmed"):
        _generate(tmp_path, esco_mapping=None)


def test_rn405_esco_without_one_of_the_languages_fails(tmp_path: Path) -> None:
    esco = _copy(ESCO, tmp_path / "esco_input")
    (esco / "fictitious_skills_pt.csv").unlink()
    with pytest.raises(ReferencesError, match=re.escape("fictitious_skills_pt.csv")):
        _generate(tmp_path / "output", esco_dir=esco)


def test_rn405_file_above_the_limit_fails_without_writing_anything(tmp_path: Path) -> None:
    generated = _generate(tmp_path / "measure")
    largest = max(len(content) for content in generated.values())
    _generate(tmp_path / "at_the_limit", max_bytes=largest)  # exactly at the limit: passes
    with pytest.raises(ReferencesError, match="limit"):
        _generate(tmp_path / "output", max_bytes=largest - 1)
    assert not (tmp_path / "output").exists()


def test_rn405_failure_when_subsetting_does_not_touch_the_previous_copy(tmp_path: Path) -> None:
    _generate(tmp_path)
    before = _files(tmp_path)
    cbo = _copy(CBO, tmp_path.parent / f"{tmp_path.name}_bad_cbo")
    (cbo / "cbo2002-ocupacao.csv").write_text("CODIGO;NOME\n", encoding="utf-8")
    with pytest.raises(ReferencesError):
        _generate(tmp_path, cbo_source=cbo, collected_on="2027-01-01")
    assert _files(tmp_path) == before


def test_rn405_failure_when_writing_does_not_touch_the_previous_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _generate(tmp_path)
    before = _files(tmp_path)
    original_replace = os.replace
    calls = {"n": 0}

    def failing_replace(source: str, target: str) -> None:
        calls["n"] += 1
        if calls["n"] == 2:  # after moving the old directory away, when putting the new one in
            raise OSError("No space left on device")
        original_replace(source, target)

    monkeypatch.setattr(script.os, "replace", failing_replace)
    with pytest.raises(OSError, match="No space"):
        _generate(tmp_path, collected_on="2027-01-01")
    monkeypatch.undo()
    assert _files(tmp_path) == before
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []


def test_rn405_new_collection_leaves_no_old_files(tmp_path: Path) -> None:
    _generate(tmp_path)
    (tmp_path / "esco" / "skills_xx.csv").write_text("left over from an old collection\n")
    _generate(tmp_path, esco_version="v9")
    assert not (tmp_path / "esco" / "skills_xx.csv").exists()
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".")] == []


def test_rn405_can_generate_only_the_cbo(tmp_path: Path) -> None:
    _generate(tmp_path, esco_dir=None, esco_version=None, esco_mapping=None)
    assert (tmp_path / "cbo" / "metadata.json").is_file()
    assert not (tmp_path / "esco").exists()


# ------------------------------------------------------------------------------------- CLI


def test_rn405_tests_do_not_write_to_data_references(temporary_default_output: Path) -> None:
    """Without --output, the script writes to the default output, which the conftest swaps."""
    assert main(["--collected-on", DATE, "--cbo-source", str(CBO)]) == 0
    assert (temporary_default_output / "cbo" / "occupations.csv").is_file()


def test_rn405_default_output_is_data_references() -> None:
    repository_root = Path(__file__).resolve().parents[3]
    assert repository_root == script.ROOT
    assert (repository_root / "data" / "references").is_dir()


def test_rn405_cli_with_an_error_exits_with_code_1_and_a_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["--output", str(tmp_path), "--esco-dir", str(ESCO), "--esco-version", "v0"])
    assert code == 1
    assert "have not been confirmed" in capsys.readouterr().err


def test_rn405_help_lists_the_options() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, check=True
    )
    for option in ("--output", "--collected-on", "--cbo-source", "--esco-dir", "--esco-mapping"):
        assert option in result.stdout
    assert "--languages" not in result.stdout  # ESCO always comes out in pt and en


def test_rn405_utf8_with_a_c1_control_character_is_refused(tmp_path: Path) -> None:
    """U+0096 in UTF-8 is the typical sign of Windows-1252 text converted twice."""
    cbo = _copy(CBO, tmp_path / "cbo_input")
    (cbo / "cbo2002-familia.csv").write_bytes(b"CODIGO;TITULO\n9999;Fam\xc2\x96lia\n")
    with pytest.raises(ReferencesError, match="Windows-1252"):
        _generate(tmp_path / "output", cbo_source=cbo, esco_dir=None)
