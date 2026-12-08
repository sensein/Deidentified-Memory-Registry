"""One error type for every malformed input, with a stable machine-readable code."""
from __future__ import annotations


class MemoryFormatError(ValueError):
    """A snapshot, container, bundle or paste export failed validation.

    ``code`` is a short stable token (for example ``checksum``, ``row_binding``,
    ``replay``) that tests and callers can match on; ``str(error)`` is the message.
    """

    def __init__(self, code: str, message: str | None = None):
        self.code = code
        super().__init__(message or code)


def require(condition: bool, code: str, message: str | None = None) -> None:
    if not condition:
        raise MemoryFormatError(code, message)
