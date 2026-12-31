"""Language detector with lingua (RN-203; task 04.6).

The detector runs in the code, without an LLM, on the extracted text before anonymization. Its
language set is larger than pt and en, so that "another language" is detected as such and
`decide_language` (task 04.3) refuses it.

Two kinds of tests:

- over short resume-like texts written here, clearly synthetic (fictitious companies and
  institutions, no name, contact or document);
- over the resumes of the stage 3 test set, as section 13 asks for the calibration of
  `MIN_LANGUAGE_CONFIDENCE`. Those cases are written by tasks 03.3 to 03.5 (loaded by
  `evaluation.cases` from task 03.2); while they do not exist, these tests are skipped with that
  reason, never faked.
"""

import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from gradus.adapters.language import lingua_detector
from gradus.adapters.language.lingua_detector import DETECTED_LANGUAGES, LinguaLanguageDetector
from gradus.config import Parameters
from gradus.domain.models import ContentLanguage
from gradus.domain.resume import LanguageDetection, RejectionReason, decide_language

MIN_LANGUAGE_CONFIDENCE = Parameters().min_language_confidence  # 0.8 in section 13

CASES_FOLDER = Path(__file__).resolve().parents[3] / "evaluation" / "data"
CASES_MISSING = (
    "stage 3 test set not written yet: tasks 03.3 to 03.5 write the TEC_DEV cases in "
    "evaluation/data/TEC_DEV/ (loaded by evaluation.cases, task 03.2)"
)

# Synthetic resume-like texts: fictitious companies and institutions, no personal data.
SYNTHETIC_PT = """\
Resumo profissional
Desenvolvedora de software com seis anos de experiência em sistemas web, APIs REST e
integração contínua. Gosto de trabalhar com equipes pequenas e de melhorar a qualidade do código.

Experiência
Empresa Fictícia de Logística Ltda. — Desenvolvedora Pleno (2021 a 2026)
- Mantive o serviço de rastreamento de pedidos em Python e PostgreSQL.
- Reduzi o tempo de resposta da API ao revisar as consultas mais lentas.
- Orientei duas pessoas recém-contratadas nas revisões de código.

Formação
Bacharelado em Sistemas de Informação, Faculdade Exemplo do Interior.
"""

SYNTHETIC_EN = """\
Professional summary
Software developer with six years of experience building web systems, REST APIs and
continuous integration pipelines. I enjoy working in small teams and improving code quality.

Experience
Fictional Logistics Company Inc. — Mid-level Developer (2021 to 2026)
- Maintained the order tracking service written in Python and PostgreSQL.
- Reduced the API response time by reviewing the slowest database queries.
- Mentored two new hires during code reviews.

Education
Bachelor's degree in Information Systems, Example Valley College.
"""

SYNTHETIC_ES = """\
Resumen profesional
Desarrolladora de software con seis años de experiencia en sistemas web, APIs REST e
integración continua. Me gusta trabajar en equipos pequeños y mejorar la calidad del código.

Experiencia
Empresa Ficticia de Logística S.L. — Desarrolladora (2021 a 2026)
- Mantuve el servicio de seguimiento de pedidos en Python y PostgreSQL.
- Reduje el tiempo de respuesta de la API al revisar las consultas más lentas.
- Orienté a dos personas recién contratadas en las revisiones de código.

Formación
Licenciatura en Sistemas de Información, Universidad Ejemplo del Valle.
"""


@pytest.fixture(scope="module")
def detector() -> LinguaLanguageDetector:
    return LinguaLanguageDetector()


# ---------------------------------------------------------------- synthetic texts written here


def test_rn203_pt_resume_text_detected_as_pt(detector: LinguaLanguageDetector) -> None:
    detection = detector.detect(SYNTHETIC_PT)

    assert detection.language == "pt"
    assert detection.confidence >= MIN_LANGUAGE_CONFIDENCE
    assert decide_language(detection, min_confidence=MIN_LANGUAGE_CONFIDENCE) is ContentLanguage.PT


def test_rn203_en_resume_text_detected_as_en(detector: LinguaLanguageDetector) -> None:
    detection = detector.detect(SYNTHETIC_EN)

    assert detection.language == "en"
    assert detection.confidence >= MIN_LANGUAGE_CONFIDENCE
    assert decide_language(detection, min_confidence=MIN_LANGUAGE_CONFIDENCE) is ContentLanguage.EN


def test_rn203_other_language_rejected(detector: LinguaLanguageDetector) -> None:
    """Spanish is detected as Spanish, with confidence, so it is refused as another language
    (not merely as an uncertain detection)."""
    detection = detector.detect(SYNTHETIC_ES)

    assert detection.language == "es"
    assert (
        decide_language(detection, min_confidence=MIN_LANGUAGE_CONFIDENCE)
        is RejectionReason.LANGUAGE_NOT_ACCEPTED
    )


# Short synthetic sentences in languages close to none of the accepted ones by script or family.
# With a small set (pt, en, es, fr, it, de, nl) the first came out as English (0.83) and the second
# as Portuguese (0.81), so they would have gone on (measured in task 04.6).
OTHER_LANGUAGES = {
    "pl": "Programista z doświadczeniem w tworzeniu systemów internetowych i baz danych.",
    "vi": "Lập trình viên phần mềm có kinh nghiệm về hệ thống web và cơ sở dữ liệu.",
    "ru": "Разработчик программного обеспечения с опытом работы с веб-системами и базами данных.",
}


@pytest.mark.parametrize("language", sorted(OTHER_LANGUAGES))
def test_rn203_language_far_from_pt_and_en_is_not_accepted(
    detector: LinguaLanguageDetector, language: str
) -> None:
    detection = detector.detect(OTHER_LANGUAGES[language])

    assert detection.language == language
    assert (
        decide_language(detection, min_confidence=MIN_LANGUAGE_CONFIDENCE)
        is RejectionReason.LANGUAGE_NOT_ACCEPTED
    )


def test_rn203_detected_languages_are_more_than_pt_and_en() -> None:
    assert {"pt", "en"} < DETECTED_LANGUAGES
    assert all(len(code) == 2 and code.islower() for code in DETECTED_LANGUAGES)


@pytest.mark.parametrize("text", ["", "   \n\t ", "1234 5678 !!! --- 2021/2026"])
def test_rn203_text_without_words_has_no_language(
    detector: LinguaLanguageDetector, text: str
) -> None:
    detection = detector.detect(text)

    assert detection == LanguageDetection(language=None, confidence=0.0)
    assert (
        decide_language(detection, min_confidence=MIN_LANGUAGE_CONFIDENCE)
        is RejectionReason.LANGUAGE_UNCERTAIN
    )


@pytest.mark.parametrize(
    "text", [SYNTHETIC_PT, SYNTHETIC_EN, SYNTHETIC_ES, *OTHER_LANGUAGES.values()]
)
def test_rn203_confidence_is_that_of_the_detected_language(
    detector: LinguaLanguageDetector, text: str
) -> None:
    detection = detector.detect(text)
    values = lingua_detector._detector().compute_language_confidence_values(text)
    top = max(values, key=lambda value: value.value)

    assert detection.language == top.language.iso_code_639_1.name.lower()
    assert detection.confidence == pytest.approx(top.value)
    assert isinstance(detection.confidence, float)


# ---------------------------------------------------------------- loaded once per process


def test_lingua_detector_creating_the_adapter_does_not_load_the_models(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    builds: list[int] = []
    monkeypatch.setattr(lingua_detector, "_shared", None)
    monkeypatch.setattr(lingua_detector, "_build_detector", lambda: builds.append(1))

    LinguaLanguageDetector()

    assert builds == []


def test_lingua_detector_is_built_once_across_threads_and_instances(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real = lingua_detector._build_detector
    builds: list[int] = []

    def slow_build() -> Any:
        builds.append(1)
        time.sleep(0.05)  # widens the race window
        return real()

    monkeypatch.setattr(lingua_detector, "_shared", None)
    monkeypatch.setattr(lingua_detector, "_build_detector", slow_build)
    results: list[LanguageDetection] = []
    start = threading.Barrier(8)

    def work() -> None:
        start.wait()
        results.append(LinguaLanguageDetector().detect(SYNTHETIC_EN))

    threads = [threading.Thread(target=work) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert builds == [1]
    assert len(results) == 8
    assert {result.language for result in results} == {"en"}


# ---------------------------------------------------------------- resumes in the test set


def _resumes_in_the_set() -> Iterator[tuple[str, str, str]]:
    """(case id, resume language, filled resume text) of every stage 3 case; skips while the
    cases or their loader do not exist."""
    case_files = sorted(CASES_FOLDER.glob("*/*.yaml"))
    if not case_files:
        pytest.skip(CASES_MISSING)
    # Adjust this helper (the import below and the FilledCase fields read in the loop) when
    # task 03.2 defines `evaluation.cases.load_cases` and `FilledCase`.
    try:
        from evaluation.cases import load_cases  # type: ignore[import-not-found]
    except ModuleNotFoundError as error:
        if error.name not in {"evaluation.cases", "evaluation"}:
            raise
        pytest.skip(CASES_MISSING)
    for folder in sorted({path.parent for path in case_files}):
        for case in load_cases(folder):
            try:
                case_id = str(case.metadata.id)
                language = str(getattr(case.metadata.resume_language, "value", None) or "")
                language = language or str(case.metadata.resume_language)
                text = str(case.resume_text)
            except AttributeError as error:  # the 03.2 schema differs from what was assumed here
                pytest.fail(f"adjust this helper to the FilledCase of task 03.2: {error}")
            yield case_id, language.lower(), text


def _detections_by_language(
    detector: LinguaLanguageDetector, language: str
) -> list[tuple[str, LanguageDetection]]:
    found = [
        (case_id, detector.detect(text))
        for case_id, case_language, text in _resumes_in_the_set()
        if case_language == language
    ]
    if not found:
        pytest.skip(f"no {language} resume in the stage 3 test set yet ({CASES_MISSING})")
    return found


def test_rn203_pt_resumes_in_the_set_detected_as_pt(detector: LinguaLanguageDetector) -> None:
    wrong = [
        (case_id, detection.language)
        for case_id, detection in _detections_by_language(detector, "pt")
        if detection.language != "pt"
    ]
    assert wrong == []


def test_rn203_en_resumes_in_the_set_detected_as_en(detector: LinguaLanguageDetector) -> None:
    wrong = [
        (case_id, detection.language)
        for case_id, detection in _detections_by_language(detector, "en")
        if detection.language != "en"
    ]
    assert wrong == []


def test_rn203_all_cases_pass_the_confidence_threshold(detector: LinguaLanguageDetector) -> None:
    """Section 13: `MIN_LANGUAGE_CONFIDENCE` is calibrated on the set; no case falls below it."""
    below = [
        (case_id, round(detection.confidence, 3))
        for case_id, _, text in _resumes_in_the_set()
        if (detection := detector.detect(text)).confidence < MIN_LANGUAGE_CONFIDENCE
    ]
    assert below == []
