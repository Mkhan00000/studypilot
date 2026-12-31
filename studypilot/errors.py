"""Errors the user can do something about.

Every error has a plain-English message that is safe to show on screen. The UI
catches `StudyPilotError` and displays it, so an expected problem (corrupt file,
missing key, rate limit) never becomes a stack trace.
"""


class StudyPilotError(Exception):
    """Base class. `str(error)` is always a message written for the student."""


# --- Files ---------------------------------------------------------------
class ExtractionError(StudyPilotError):
    """The uploaded file could not be read."""


class UnsupportedFileError(ExtractionError):
    pass


class EmptyFileError(ExtractionError):
    pass


class CorruptFileError(ExtractionError):
    pass


class ProtectedFileError(ExtractionError):
    pass


class FileTooLargeError(ExtractionError):
    pass


class NoTextError(ExtractionError):
    pass


class LibraryFullError(StudyPilotError):
    pass


# --- Local embedding model -------------------------------------------------
class EmbeddingError(StudyPilotError):
    pass


# --- Language model ----------------------------------------------------------
class LLMError(StudyPilotError):
    """The language model could not produce a usable answer."""


class MissingKeyError(LLMError):
    pass


class InvalidKeyError(LLMError):
    pass


class RateLimitedError(LLMError):
    pass


class DailyLimitError(RateLimitedError):
    """Waiting a minute does not help."""


class LLMConnectionError(LLMError):
    pass


class BadLLMOutputError(LLMError):
    pass
