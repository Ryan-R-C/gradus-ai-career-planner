"""Reading pasted text (RN-201, RN-202; task 04.4)."""

from gradus.ports.resume_reader import ExtractedText


def read_pasted_text(text: str) -> ExtractedText:
    """RN-201: pasted text is accepted as it is; it has no pages (RN-202, Q-04-4 option (a)).

    Which reason an empty or blank pasted text gets is rule question #117; until it is answered,
    that check is left to task 04.13 and the text goes on unchanged.
    """
    if not isinstance(text, str):
        raise TypeError("pasted text must be a str")
    return ExtractedText(text=text, pages=None)
