"""Shared parser output contract; locators refer to the original document."""

from dataclasses import dataclass
from typing import Literal


class ParseError(ValueError):
    """Unsupported, malformed or incomplete document extraction."""


@dataclass(frozen=True)
class ParsedBlock:
    """Extracted text and a format-specific, one-based source locator."""

    content: str
    locator: str
    kind: Literal["paragraph", "heading", "table_row", "page"]
    cells: tuple[str, ...] = ()


def decode_text(raw: bytes) -> str:
    """Decode strict UTF-8; reject binary data."""
    try:
        value = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ParseError("source must be UTF-8") from exc
    if "\x00" in value:
        raise ParseError("binary text is not supported")
    return value
