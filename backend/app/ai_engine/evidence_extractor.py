"""Evidence extraction that only returns transcript-backed text spans."""

from pydantic import BaseModel, ConfigDict, Field


class EvidenceError(ValueError):
    """Raised when evidence cannot be tied unambiguously to the transcript."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class EvidenceSpan(BaseModel):
    """Exact transcript substring and zero-based, end-exclusive character range."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(min_length=1)
    start_char: int = Field(ge=0)
    end_char: int = Field(gt=0)


def extract_evidence(
    transcript: str,
    evidence_text: str,
    *,
    start_char: int | None = None,
    end_char: int | None = None,
) -> EvidenceSpan:
    """Validate a supplied span or find one unique exact occurrence.

    If the quote appears more than once, an explicit offset is required. This
    prevents a plausible but untraceable model quotation from being accepted.
    Offsets count Python Unicode characters, matching the database columns.
    """
    if not evidence_text:
        raise EvidenceError("empty_evidence", "Evidence text must not be empty.")
    if (start_char is None) != (end_char is None):
        raise EvidenceError("incomplete_offsets", "Both evidence offsets must be supplied together.")

    if start_char is not None and end_char is not None:
        if start_char < 0 or end_char <= start_char or end_char > len(transcript):
            raise EvidenceError("invalid_offsets", "Evidence offsets are outside the transcript.")
        if transcript[start_char:end_char] != evidence_text:
            raise EvidenceError(
                "unsupported_evidence", "Evidence does not match the supplied transcript span."
            )
        return EvidenceSpan(text=evidence_text, start_char=start_char, end_char=end_char)

    first = transcript.find(evidence_text)
    if first < 0:
        raise EvidenceError("unsupported_evidence", "Evidence does not occur in the transcript.")
    second = transcript.find(evidence_text, first + 1)
    if second >= 0:
        raise EvidenceError(
            "ambiguous_evidence", "Evidence occurs more than once; an exact span is required."
        )
    return EvidenceSpan(text=evidence_text, start_char=first, end_char=first + len(evidence_text))


def is_evidence_traceable(transcript: str, evidence_text: str, start_char: int, end_char: int) -> bool:
    """Return whether the exact half-open span points to the quoted source text."""
    try:
        extract_evidence(
            transcript,
            evidence_text,
            start_char=start_char,
            end_char=end_char,
        )
    except EvidenceError:
        return False
    return True
