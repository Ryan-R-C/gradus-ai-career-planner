"""Language detector with lingua (RN-203; task 04.6; stage 4, technical decision 5).

The language is detected in the code, without an LLM, on the extracted text before
anonymization. Deciding whether the resume goes on is `decide_language`'s (domain, task 04.3);
this adapter only reports the most likely language and its confidence.

Language set: all the languages lingua knows (75, `Language.all()`), not only pt and en. A
detector that only knew pt and en would call any text one of the two, so "another language" could
never be refused. A smaller set was measured and rejected in task 04.6: with pt, en, es, fr, it,
de and nl (about 32 MiB of resident memory), a synthetic Polish sentence came out as English with
confidence 0.83 and a Vietnamese one as Portuguese with 0.81, both above `MIN_LANGUAGE_CONFIDENCE`
(0.8), so they would go on as accepted languages: a language outside the set is pushed onto the
nearest one in it. Cost of the whole set, measured on the development container: building the
detector takes about 1 ms; the models load on the first detection (about 11 ms and about 160 to
178 MiB of resident memory), once per process.

Known limit: a Portuguese resume written mostly in English technical vocabulary may be detected
as en (it still goes on, by RN-203) or get a confidence below `MIN_LANGUAGE_CONFIDENCE` (refused
as `LANGUAGE_UNCERTAIN`). A short synthetic line of that kind came out as en with 0.25. The
anonymizer engine follows the detected language (stage 4, decision 6), so such a resume would be
anonymized with the English engine: a question for the author, to be calibrated on the stage 3
set.

lingua's confidence values are relative to this set (they add up to 1 over the configured
languages), so the confidence reported is that of the top language among them. A text with no
letters gets every value at 0, which becomes `LanguageDetection(None, 0.0)`.

The detector (lingua, high accuracy mode) is built once per process, on the first `detect`,
behind a lock; lingua 2.2.0 loads the models on that first detection even when asked to preload
them; every `LinguaLanguageDetector` instance shares it. Nothing is written to disk and nothing
is logged (RN-208, RN-804).
"""

import threading
from typing import Final

from lingua import Language, LanguageDetector, LanguageDetectorBuilder

from gradus.domain.resume import LanguageDetection

DETECTED_LANGUAGES: Final = frozenset(
    language.iso_code_639_1.name.lower() for language in Language.all()
)
"""RN-203: the ISO 639-1 codes the detector can report."""

_lock = threading.Lock()
_shared: LanguageDetector | None = None


def _build_detector() -> LanguageDetector:
    return LanguageDetectorBuilder.from_all_languages().with_preloaded_language_models().build()


def _detector() -> LanguageDetector:
    """The process's single detector, built on first use (double-checked under a lock)."""
    global _shared
    detector = _shared
    if detector is None:
        with _lock:
            detector = _shared
            if detector is None:
                detector = _build_detector()
                _shared = detector
    return detector


class LinguaLanguageDetector:
    """RN-203: `LanguageDetector` port over lingua, with every language lingua knows.

    Creating an instance is cheap; the models are loaded once per process, on the first `detect`.
    """

    def detect(self, text: str) -> LanguageDetection:
        """RN-203: the most likely language (ISO 639-1, lowercase) and its confidence, from 0 to
        1; `None` and 0 when the text has nothing to detect."""
        values = _detector().compute_language_confidence_values(text)
        top = max(values, key=lambda value: value.value, default=None)
        if top is None or top.value <= 0.0:
            return LanguageDetection(language=None, confidence=0.0)
        confidence = min(max(float(top.value), 0.0), 1.0)
        return LanguageDetection(
            language=top.language.iso_code_639_1.name.lower(), confidence=confidence
        )
