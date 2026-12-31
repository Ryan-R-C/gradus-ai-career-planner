"""Port for detecting the language of the extracted text (RN-203; task 04.1).

The detection runs in the code, without an LLM, on the extracted text before anonymization.
"""

from typing import Protocol

from gradus.domain.resume import LanguageDetection


class LanguageDetector(Protocol):
    """Detects the language of a text among more languages than Portuguese and English, so that
    "another language" can be told apart (RN-203)."""

    def detect(self, text: str) -> LanguageDetection:
        """RN-203: the detected language (ISO 639-1 code) and the confidence, from 0 to 1."""
        ...
