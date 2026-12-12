"""Page-level extraction of digitally born PDFs (no OCR or table inference)."""

from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from medsim.knowledge.parsers.base import ParsedBlock, ParseError

MAX_PAGES = 200
MAX_PAGE_STREAM = 8 * 1024 * 1024
MAX_OUTPUT_CHARS = 2_000_000


def parse_pdf(raw: bytes) -> list[ParsedBlock]:
    """Reject encrypted, oversized and textless pages; preserve page numbers."""
    try:
        reader = PdfReader(BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise ParseError("encrypted PDF is not supported")
        if not 0 < len(reader.pages) <= MAX_PAGES:
            raise ParseError("PDF page count exceeds limit or is empty")
        result = []
        total = 0
        for number, page in enumerate(reader.pages, 1):
            stream = page.get_contents()
            if stream is not None and len(stream.get_data()) > MAX_PAGE_STREAM:
                raise ParseError("PDF page stream exceeds limit")
            value = page.extract_text()
            if not value or not value.strip():
                raise ParseError(f"PDF page {number} has no extractable text; OCR required")
            total += len(value)
            if total > MAX_OUTPUT_CHARS:
                raise ParseError("PDF extracted text exceeds limit")
            result.append(ParsedBlock(value, f"pdf:page:{number}", "page"))
        return result
    except (PdfReadError, OSError, KeyError, IndexError, TypeError, ValueError) as exc:
        if isinstance(exc, ParseError):
            raise
        raise ParseError("invalid PDF or unsupported PDF structure") from exc
