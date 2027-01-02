"""Anonymizer with Presidio and spaCy (RN-204, RN-205, RN-804; tasks 04.7, 04.8 and 04.9; stage 4,
technical decisions 6 to 9; docs/adr/0006).

What is replaced, in three passes over the text, in decision 7 order:

1. URL and email, whole, by regular expression, before anything else (decision 7), so that a
   name inside them disappears with them. A URL (with a scheme, starting with `www.` or written
   as `host.tld` followed by a path, query, fragment or port; `links.py`, task 04.10) becomes
   `[LINK_n]`, numbered by the session context: a URL the context already has keeps its number,
   a new one gets the next (RN-206). Where the two overlap, the longer span wins.
2. Documents and phone numbers (task 04.8), address and birth (task 04.9), with Gradus's
   recognizers in `recognizers.py` (CPF, RG and phone by layout; CNH, passport and professional
   registration after a context word; street with its type or suffix and a number, CEP by
   layout or after its word; birth date and age by context word), on the text of pass 1: a
   document becomes `[DOCUMENTO]`, a phone `[TELEFONE]`, an address `[ENDERECO]` and a birth
   date or age `[NASCIMENTO]`. A span that touches a marker of pass 1 is dropped; between the
   others the longer span wins, then the higher score, then the decision 7 order (DOCUMENT,
   PHONE, ADDRESS, BIRTH).
3. The person's name as spaCy recognizes it (PERSON entities, through Presidio's analyzer), on
   the text of pass 2, line by line, so the markers are not read as names and a name is not
   joined with the next line. A recognized span is cut at the markers of passes 1 and 2, and
   each piece with a letter becomes `[NOME]`.

Then the final check (decision 8): regular expressions for email, URL, CPF and phone run on the
output, independently of the passes above; if any matches, `AnonymizationFailure` and nothing goes
on (RN-205). It stays broader than pass 2 (any run of nine digits or more), so a number the
recognizers miss still fails, on the safe side.

Address and birth (task 04.9) are recognizers of pass 2 too (`AddressRecognizer` and
`BirthRecognizer` in `recognizers.py`): street, number and postal code become `[ENDERECO]`, the
date of birth and the age `[NASCIMENTO]`, under the same overlap rule. The links, their numbering
and their kind live in `links.py` and `proof_domains.py` (04.10).

The person's name learned from the resume (task 04.12, `name.py`): before pass 1 the name parts
are learned from the header of the original text (or taken from `context.name_parts` when the
context has them), and between passes 2 and 3 every occurrence of the learned name becomes
`[NOME]`; the parts go only into the returned context (RN-803). The final check also fails when
the learned first name, a sequence of parts or a joined-up form is left in the output.

Engine: one Presidio `AnalyzerEngine` per spaCy model, so per language (decision 6), built lazily
on the first text of that language, once per process, behind a lock; a failed load is not cached.
The models are installed as packages locked in `uv.lock` and are never downloaded at runtime:
Presidio's own loader would download a missing model, so `_LocalSpacyNlpEngine` loads it with
`spacy.load` only, and a missing model is an `AnonymizationFailure`.

Nothing is logged and nothing is written to disk (RN-804, RN-208). Presidio and spaCy log through
`logging`; the paths used here log no text: Presidio's context enhancer, which logs the words
around an entity at DEBUG, is replaced by `_NoContextEnhancer`, Presidio's email recognizer
(which uses tldextract, which may fetch and cache a suffix list) is not used, and the decision
process tracer stays off. `tests/adapters/anonymization` checks it with caplog at DEBUG.

Memory: spaCy's `StringStore` keeps every token it has seen, names included, while the engine
lives; rebuilding the engine every N texts is a follow-up (ADR 0006; note on task 04.15). The
frames of an `AnonymizationFailure` hold the raw text in their locals: error reporting must not
capture traceback locals (stage 8).

Determinism (decision 9; RN-501): spaCy on the CPU gives the same entities for the same text, and
the replacements are applied in a fixed order, so the same text, context and language give the
same result.
"""

import re
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final, cast

import spacy
from presidio_analyzer import (
    AnalyzerEngine,
    EntityRecognizer,
    RecognizerRegistry,
    RecognizerResult,
)
from presidio_analyzer.context_aware_enhancers import ContextAwareEnhancer
from presidio_analyzer.nlp_engine import NerModelConfiguration, NlpArtifacts, SpacyNlpEngine
from presidio_analyzer.predefined_recognizers import SpacyRecognizer
from spacy.language import Language

from gradus.adapters.anonymization.links import find_links, link_number
from gradus.adapters.anonymization.name import (
    has_learned_name_left,
    learn_name_parts,
    replace_learned_name,
)
from gradus.adapters.anonymization.recognizers import (
    ADDRESS_ENTITY,
    BIRTH_ENTITY,
    DOCUMENT_ENTITY,
    PHONE_ENTITY,
    GradusRecognizer,
    address_and_birth_recognizers,
    document_and_phone_recognizers,
    fold,
)
from gradus.domain.models import ContentLanguage
from gradus.domain.resume import MarkerType
from gradus.ports.anonymizer import (
    AnonymizationContext,
    AnonymizationFailure,
    AnonymizationResult,
    AnonymizedText,
    fail_without_text,
)

SPACY_MODELS: Final[Mapping[ContentLanguage, str]] = MappingProxyType(
    {ContentLanguage.PT: "pt_core_news_sm", ContentLanguage.EN: "en_core_web_sm"}
)
"""Decision 6 and docs/adr/0006: the spaCy pipeline per accepted language (version 3.8.0 of each,
locked in `uv.lock`)."""

_PRESIDIO_LANGUAGE: Final[Mapping[ContentLanguage, str]] = MappingProxyType(
    {ContentLanguage.PT: "pt", ContentLanguage.EN: "en"}
)

_PERSON: Final = "PERSON"
_PERSON_LABELS: Final = ("PER", "PERSON")
"""The person label of each model: `PER` in pt_core_news_sm, `PERSON` in en_core_web_sm."""

_IGNORED_LABELS: Final = (
    # pt_core_news_sm
    "LOC",
    "MISC",
    "ORG",
    # en_core_web_sm
    "CARDINAL",
    "DATE",
    "EVENT",
    "FAC",
    "GPE",
    "LANGUAGE",
    "LAW",
    "MONEY",
    "NORP",
    "ORDINAL",
    "PERCENT",
    "PRODUCT",
    "QUANTITY",
    "TIME",
    "WORK_OF_ART",
)
"""RN-204: companies, institutions, places and dates stay, so every label but the person's is
ignored (the labels listed in each model's meta.json, version 3.8.0)."""

# ---------------------------------------------------------------- pass 1: URL and email

_EMAIL: Final = re.compile(r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,}")
"""RN-204: an email address (Unicode letters allowed in the local part and the domain)."""

_LINE: Final = re.compile(r"[^\r\n]+")

# ---------------------------------------------------------------- final check (decision 8)

_LEFTOVER: Final = re.compile(
    "|".join(
        (
            # email: anything@anything, with the ASCII or the fullwidth at sign; broader than
            # _EMAIL on purpose ("name@localhost", "name@[192.168.0.1]", "name＠example.org")
            r"\S[@\uff20]\S",
            # URL with a scheme or starting with www.
            r"\b[a-z][a-z0-9+.-]*://\S",
            r"\bwww\.\S",
            # URL without a scheme: host.tld/, ?x, #x or :port ("github.com/name",
            # "joão.example.org/x", "example.org?tab=1"); labels may have accents and "_";
            # pass 1 replaces these
            r"(?<![\w.-])[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,}(?:/|[?#]\S|:\d{1,5}(?!\d))",
        )
    ),
    re.IGNORECASE,
)
"""RN-205: emails and URLs that must never be left in the output. Spelled-out forms such as
"name (at) example.org" are not caught; they are for task 04.8 or later. A technology name with
a slash after it ("Node.js/React") also matches and fails, on the safe side."""

_DIGIT_RUN: Final = re.compile(r"\+?\d(?:[ \t.()+-]{0,3}\d)*")
"""Digits with spaces, dots, parentheses, plus signs or hyphens between them, on one line (run on
the folded text, so Unicode dashes and spaces count as "-" and " "). Commas and slashes are not
separators here, so amounts ("R$ 1.200.000,00") and law numbers ("13.709/2018") pass."""

_CPF_SHAPED: Final = re.compile(r"(?<!\d)\d{3}[ .,/_-]\d{3}[ .,/_-]\d{3}[ .,/_-]?\d{2}(?!\d)")
"""RN-205 (L5): a CPF written with commas, slashes or underscores between its groups
("123,456,789-09", "123/456/789-09", "123_456_789_09"), which `_DIGIT_RUN` does not join."""

_MIN_LEFTOVER_DIGITS: Final = 9
"""RN-205: a run of digits this long or longer is taken as a CPF (11 digits) or a phone number
(9 to 13 digits with country and area code), or as several numbers written together, which may
hide one. Dates, periods and versions have fewer digits in a run ("2019-2022", "01/2020 a
03/2023", "Python 3.12.1"). An 8-digit local number without area code ("9876-5432") is not
caught here; the phone recognizer replaces it after a phone word."""

_YEAR_RANGE: Final = re.compile(
    r"(?:\d{1,2}/){0,2}(?:19|20)\d\d[ \t]*-[ \t]*(?:\d{1,2}/){0,2}(?:19|20)\d\d(?!\d)"
)
"""M5: a period of years, with or without month and day ("2019-2022", "2019 – 2022" once folded,
"01/2020 - 03/2023"), taken out before the digits are counted, so that "Java 17 (2021-2023)"
passes; a phone next to it still has its own run."""

_AREA_CODE_BEFORE: Final = re.compile(r"\([ \t]?0?\d{2}[ \t]?\)[ \t]?\Z")


def _without_year_ranges(text: str) -> str:
    """The text with each year range replaced by "|", unless an area code in parentheses comes
    right before it ("(11) 2021-2023" is a phone number)."""
    pieces: list[str] = []
    position = 0
    for match in _YEAR_RANGE.finditer(text):
        if match.start() > 0 and text[match.start() - 1].isdigit():
            continue
        if _AREA_CODE_BEFORE.search(text, max(0, match.start() - 8), match.start()):
            continue
        pieces.extend((text[position : match.start()], "|"))
        position = match.end()
    pieces.append(text[position:])
    return "".join(pieces)


def has_personal_data_left(text: str) -> bool:
    """RN-205 (decision 8): whether an email, URL, CPF or phone number is left in `text`.

    Runs on the folded copy of the text (Unicode dashes, spaces, fullwidth forms and digits made
    ASCII; H1 of the 04.8 privacy review)."""
    folded = fold(text)
    if _LEFTOVER.search(folded) is not None or _CPF_SHAPED.search(folded) is not None:
        return True
    return any(
        sum(c.isdigit() for c in run.group()) >= _MIN_LEFTOVER_DIGITS
        for run in _DIGIT_RUN.finditer(_without_year_ranges(folded))
    )


_ORDER: Final = (
    MarkerType.LINK,
    MarkerType.EMAIL,
    MarkerType.DOCUMENT,
    MarkerType.PHONE,
    MarkerType.ADDRESS,
    MarkerType.BIRTH,
    MarkerType.NAME,
)
"""Decision 7: the order the data are looked for in, which also breaks ties between spans of
the same length and score."""


@dataclass(frozen=True, slots=True)
class _Span:
    start: int
    end: int
    marker_type: MarkerType
    score: float = 1.0

    @property
    def length(self) -> int:
        return self.end - self.start


def _find_direct_identifiers(text: str) -> list[_Span]:
    """Decision 7: the URL and email spans of `text`, before anything else is looked for."""
    spans = [_Span(m.start(), m.end(), MarkerType.EMAIL) for m in _EMAIL.finditer(text)]
    spans.extend(_Span(start, end, MarkerType.LINK) for start, end in find_links(text))
    return spans


def _without_overlaps(spans: Iterable[_Span]) -> list[_Span]:
    """Decision 7: on overlap the longer span wins (then the earlier one, then the higher score,
    then the decision 7 order: LINK over EMAIL, DOCUMENT over PHONE), so the result does not
    depend on the order the spans were found in."""
    kept: list[_Span] = []
    ranked = sorted(
        spans, key=lambda s: (-s.length, s.start, -s.score, _ORDER.index(s.marker_type))
    )
    for span in ranked:
        if all(span.end <= other.start or span.start >= other.end for other in kept):
            kept.append(span)
    return sorted(kept, key=lambda s: s.start)


def _replace_spans(
    text: str, spans: Iterable[_Span], links: list[str], counts: dict[MarkerType, int]
) -> tuple[str, list[tuple[int, int]]]:
    """The text with each span (without overlaps, decision 7) replaced by its marker, and the
    ranges of the markers put in."""
    pieces: list[str] = []
    markers: list[tuple[int, int]] = []
    position = 0
    length = 0
    for span in _without_overlaps(spans):
        before = text[position : span.start]
        if span.marker_type is MarkerType.LINK:
            marker = span.marker_type.marker(link_number(text[span.start : span.end], links))
        else:
            marker = span.marker_type.marker()
        pieces.extend((before, marker))
        length += len(before)
        markers.append((length, length + len(marker)))
        length += len(marker)
        position = span.end
        counts[span.marker_type] = counts.get(span.marker_type, 0) + 1
    pieces.append(text[position:])
    return "".join(pieces), markers


def _replace_direct_identifiers(
    text: str, links: list[str], counts: dict[MarkerType, int]
) -> tuple[str, list[tuple[int, int]]]:
    """Pass 1: the text with URLs and emails replaced, and the ranges of the markers put in."""
    return _replace_spans(text, _find_direct_identifiers(text), links, counts)


# ---------------------------------------------------------------- pass 2: documents and phones

_DOCUMENT_AND_PHONE_ENTITIES: Final = (DOCUMENT_ENTITY, PHONE_ENTITY, ADDRESS_ENTITY, BIRTH_ENTITY)
"""The entities of pass 2: documents and phones (task 04.8), address and birth (task 04.9)."""
_MARKER_OF_ENTITY: Final[Mapping[str, MarkerType]] = MappingProxyType(
    {
        DOCUMENT_ENTITY: MarkerType.DOCUMENT,
        PHONE_ENTITY: MarkerType.PHONE,
        ADDRESS_ENTITY: MarkerType.ADDRESS,
        BIRTH_ENTITY: MarkerType.BIRTH,
    }
)


def _find_documents_and_phones(
    engine: AnalyzerEngine, text: str, markers: list[tuple[int, int]]
) -> list[_Span]:
    """Decision 7: the document and phone spans of the text of pass 1, from Gradus's recognizers
    in the engine's registry, in registry order; a span that touches a marker of pass 1 is
    dropped. The recognizers need no spaCy pass, so they are called directly rather than through
    `engine.analyze`."""
    entities = list(_DOCUMENT_AND_PHONE_ENTITIES)
    spans: list[_Span] = []
    for recognizer in engine.registry.recognizers:
        if not isinstance(recognizer, GradusRecognizer):
            continue
        for result in recognizer.analyze(text, entities):
            if any(result.start < m_end and result.end > m_start for m_start, m_end in markers):
                continue
            marker_type = _MARKER_OF_ENTITY[result.entity_type]
            spans.append(_Span(result.start, result.end, marker_type, result.score))
    return spans


def _replace_documents_and_phones(
    engine: AnalyzerEngine,
    text: str,
    markers: list[tuple[int, int]],
    counts: dict[MarkerType, int],
) -> tuple[str, list[tuple[int, int]]]:
    """Pass 2: documents become `[DOCUMENTO]`, phone numbers `[TELEFONE]`, street, number and
    postal code `[ENDERECO]` and birth date and age `[NASCIMENTO]` (task 04.9). The ranges returned
    are those of every marker in the new text: the ones of pass 1, moved, and the new ones."""
    spans = _without_overlaps(_find_documents_and_phones(engine, text, markers))
    ranges: list[tuple[int, int, MarkerType | None]] = sorted(
        [(start, end, None) for start, end in markers]
        + [(span.start, span.end, span.marker_type) for span in spans],
        key=lambda item: item[0],
    )
    pieces: list[str] = []
    new_markers: list[tuple[int, int]] = []
    position = 0
    shift = 0
    for start, end, marker_type in ranges:
        if marker_type is None:
            piece = text[start:end]  # a marker of pass 1 stays as it is
        else:
            piece = marker_type.marker()
            counts[marker_type] = counts.get(marker_type, 0) + 1
        pieces.extend((text[position:start], piece))
        new_markers.append((start + shift, start + shift + len(piece)))
        shift += len(piece) - (end - start)
        position = end
    pieces.append(text[position:])
    return "".join(pieces), new_markers


# ---------------------------------------------------------------- pass 3: Presidio and spaCy


class _LocalSpacyNlpEngine(SpacyNlpEngine):
    """Presidio's spaCy engine without its download: a model missing from the environment is an
    error, never a download (no network and no disk write at runtime)."""

    def load(self) -> None:
        loaded: dict[str, Language] = {}
        for model in self.models:
            name = model["model_name"]
            if not spacy.util.is_package(name):
                raise OSError("spaCy model not installed")
            loaded[model["lang_code"]] = spacy.load(name)
        self.nlp = cast(Any, loaded)  # Presidio annotates `nlp` as None until loaded


class _NoContextEnhancer(ContextAwareEnhancer):
    """No score boost by context words: only spaCy's PERSON is used, and Presidio's lemma
    enhancer logs the words around each entity at DEBUG (RN-804)."""

    def __init__(self) -> None:
        super().__init__(
            context_similarity_factor=0.0,
            min_score_with_context_similarity=0.0,
            context_prefix_count=0,
            context_suffix_count=0,
        )

    def enhance_using_context(
        self,
        text: str,
        raw_results: list[RecognizerResult],
        nlp_artifacts: NlpArtifacts,
        recognizers: list[EntityRecognizer],
        context: list[str] | None = None,
    ) -> list[RecognizerResult]:
        return raw_results


def _registry(language: str) -> RecognizerRegistry:
    """Gradus's recognizers, and no predefined one of Presidio's: documents and phone numbers
    (pass 2, task 04.8), address and birth (pass 2, task 04.9), then spaCy's PERSON (pass 3)."""
    return RecognizerRegistry(
        recognizers=[
            *document_and_phone_recognizers(language),
            *address_and_birth_recognizers(language),
            SpacyRecognizer(supported_language=language, supported_entities=[_PERSON]),
        ],
        supported_languages=[language],
    )


def _build_engine(language: str, model: str) -> AnalyzerEngine:
    nlp_engine = _LocalSpacyNlpEngine(
        models=[{"lang_code": language, "model_name": model}],
        ner_model_configuration=NerModelConfiguration(
            model_to_presidio_entity_mapping=dict.fromkeys(_PERSON_LABELS, _PERSON),
            labels_to_ignore=list(_IGNORED_LABELS),
        ),
    )
    return AnalyzerEngine(
        registry=_registry(language),
        nlp_engine=nlp_engine,
        supported_languages=[language],
        context_aware_enhancer=_NoContextEnhancer(),
    )


_lock: Final = threading.Lock()
_engines: dict[tuple[str, str], AnalyzerEngine] = {}
"""The process's engines by Presidio language and spaCy model, built on first use."""


def _engine(language: str, model: str) -> AnalyzerEngine:
    """The engine of `model`, built once per process (double-checked under a lock)."""
    key = (language, model)
    engine = _engines.get(key)
    if engine is None:
        with _lock:
            engine = _engines.get(key)
            if engine is None:
                engine = _build_engine(language, model)
                _engines[key] = engine
    return engine


def _name_pieces(
    text: str, start: int, end: int, markers: list[tuple[int, int]]
) -> Iterable[tuple[int, int]]:
    """The parts of a PERSON span outside the markers of pass 1 and without line breaks, trimmed
    of spaces and punctuation, that still have a letter."""
    cuts = sorted(
        [(m_start, m_end) for m_start, m_end in markers if m_start < end and m_end > start]
        + [(i, i + 1) for i in range(start, end) if text[i] in "\r\n"]
    )
    position = start
    for cut_start, cut_end in [*cuts, (end, end)]:
        piece_start, piece_end = position, min(cut_start, end)
        while piece_start < piece_end and not text[piece_start].isalnum():
            piece_start += 1
        while piece_end > piece_start and not text[piece_end - 1].isalnum():
            piece_end -= 1
        if any(c.isalpha() for c in text[piece_start:piece_end]):
            yield piece_start, piece_end
        position = max(position, cut_end)


def _person_spans(engine: AnalyzerEngine, line: str, language: str) -> list[tuple[int, int]]:
    """The PERSON spans spaCy finds in one line (task 04.12 learns the name from them)."""
    return [
        (result.start, result.end)
        for result in engine.analyze(text=line, language=language, entities=[_PERSON])
    ]


def _replace_names(
    engine: AnalyzerEngine,
    text: str,
    language: str,
    markers: list[tuple[int, int]],
    counts: dict[MarkerType, int],
) -> str:
    """Pass 3: PERSON spans recognized by spaCy become `[NOME]`; the longer span wins.

    Each line is analyzed on its own: a resume is a list of lines (name, contact, role, company),
    and on the whole text spaCy joins a line with the next one ("name, newline, city") into one
    person, which would turn the city into `[NOME]`.
    """
    spans: list[_Span] = []
    for line in _LINE.finditer(text):
        if not any(c.isalpha() for c in line.group()):
            continue
        offset = line.start()
        for result in engine.analyze(text=line.group(), language=language, entities=[_PERSON]):
            spans.extend(
                _Span(piece_start, piece_end, MarkerType.NAME)
                for piece_start, piece_end in _name_pieces(
                    text, offset + result.start, offset + result.end, markers
                )
            )
    pieces: list[str] = []
    position = 0
    for span in _without_overlaps(spans):
        pieces.extend((text[position : span.start], MarkerType.NAME.marker()))
        position = span.end
        counts[MarkerType.NAME] = counts.get(MarkerType.NAME, 0) + 1
    pieces.append(text[position:])
    return "".join(pieces)


class PresidioAnonymizer:
    """RN-204 and RN-205: the `Anonymizer` port over Presidio and spaCy (pt and en).

    Creating an instance is cheap; each language's engine is loaded once per process, on the
    first text of that language. `models` exists for the tests (a missing model must fail).
    """

    def __init__(self, *, models: Mapping[ContentLanguage, str] = SPACY_MODELS) -> None:
        self._models = MappingProxyType(dict(models))

    def anonymize(
        self, text: str, context: AnonymizationContext, *, language: ContentLanguage
    ) -> AnonymizationResult:
        """RN-204, RN-205 and RN-206: URLs, emails and recognized names replaced by their
        markers, the context with the new links and the count per marker type.

        Raises `AnonymizationFailure`, with no text and no chained error, when the engine
        cannot be loaded, when Presidio or spaCy raise, and when the final check finds an
        email, URL, CPF or phone number left in the output.
        """
        links = list(context.links)
        counts: dict[MarkerType, int] = {}
        output, name_parts = fail_without_text(
            lambda: self._run(text, language, context.name_parts, links, counts)
        )
        if has_personal_data_left(output) or has_learned_name_left(output, name_parts):
            raise AnonymizationFailure
        return AnonymizationResult(
            text=AnonymizedText(output),
            context=AnonymizationContext(name_parts=name_parts, links=tuple(links)),
            marker_counts=counts,
        )

    def _run(
        self,
        text: str,
        language: ContentLanguage,
        known_name_parts: tuple[str, ...],
        links: list[str],
        counts: dict[MarkerType, int],
    ) -> tuple[str, tuple[str, ...]]:
        presidio_language = _PRESIDIO_LANGUAGE[language]
        engine = _engine(presidio_language, self._models[language])
        name_parts = known_name_parts or learn_name_parts(
            text, lambda line: _person_spans(engine, line, presidio_language)
        )
        replaced, markers = _replace_direct_identifiers(text, links, counts)
        replaced, markers = _replace_documents_and_phones(engine, replaced, markers, counts)
        replaced, markers, named = replace_learned_name(replaced, markers, name_parts)
        if named:
            counts[MarkerType.NAME] = counts.get(MarkerType.NAME, 0) + named
        output = _replace_names(engine, replaced, presidio_language, markers, counts)
        return output, name_parts
