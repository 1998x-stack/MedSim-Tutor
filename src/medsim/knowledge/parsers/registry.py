"""Dispatch supported formats with explicit version and media-type metadata."""

from collections.abc import Callable
from dataclasses import dataclass

from medsim.knowledge.parsers.base import ParsedBlock, ParseError
from medsim.knowledge.parsers.docx import parse_docx
from medsim.knowledge.parsers.html import parse_html
from medsim.knowledge.parsers.pdf import parse_pdf


@dataclass(frozen=True)
class ParserSpec:
    """A stable parser contract; bump version when extraction semantics change."""

    version: str
    media_type: str
    parse: Callable[[bytes], list[ParsedBlock]]


PARSERS = {
    ".html": ParserSpec("html-blocks-v1", "text/html", parse_html),
    ".htm": ParserSpec("html-blocks-v1", "text/html", parse_html),
    ".docx": ParserSpec(
        "docx-body-v1",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document", parse_docx,
    ),
    ".pdf": ParserSpec("pypdf-pages-v1", "application/pdf", parse_pdf),
}


def parse_document(extension: str, raw: bytes) -> tuple[ParserSpec, list[ParsedBlock]]:
    """Resolve an adapter and reject empty or excessive output."""
    spec = PARSERS.get(extension.lower())
    if spec is None:
        raise ParseError("unsupported source format")
    blocks = spec.parse(raw)
    if not blocks:
        raise ParseError("no extractable document content")
    if len(blocks) > 20_000 or sum(len(block.content) for block in blocks) > 2_000_000:
        raise ParseError("extraction exceeds output limit")
    return spec, blocks
