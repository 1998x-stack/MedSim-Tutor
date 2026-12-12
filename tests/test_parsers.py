"""Exercise real document formats with generated, nonclinical fixtures."""

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from medsim.knowledge.ingestion import IngestionError, SourceMetadata, ingest
from medsim.knowledge.parsers.base import ParseError
from medsim.knowledge.parsers.docx import parse_docx
from medsim.knowledge.parsers.html import parse_html
from medsim.knowledge.parsers.pdf import parse_pdf


def make_pdf(text: str | None = "Demo page") -> bytes:
    """Generate a minimal valid PDF with an embedded text operator."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=200)
    if text:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 100 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def make_docx(body: str) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", (
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body>{body}</w:body></w:document>"
        ))
    return buffer.getvalue()


def test_html_structure():
    blocks = parse_html(b"<h1>Title</h1><script>ignore()</script><p>Hello <b>world</b></p>"
                        b"<table><tr><th>A</th><td>B</td></tr></table>")
    assert [block.kind for block in blocks] == ["heading", "paragraph", "table_row"]
    assert blocks[1].content == "Hello world"
    assert blocks[2].cells == ("A", "B")
    assert len({block.locator for block in blocks}) == 3


def test_html_merged_cells_rejected():
    with pytest.raises(ParseError, match="merged"):
        parse_html(b'<table><tr><td colspan="2">x</td></tr></table>')


def test_docx_order_and_cells():
    raw = make_docx(
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Title</w:t></w:r></w:p>'
        '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>A</w:t></w:r></w:p></w:tc>'
        '<w:tc><w:p><w:r><w:t>B</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
    )
    blocks = parse_docx(raw)
    assert blocks[0].kind == "heading"
    assert blocks[1].locator == "docx:body:2:row:1"
    assert blocks[1].cells == ("A", "B")


def test_docx_unsafe_xml():
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", '<!DOCTYPE x [<!ENTITY a "bad">]><x>&a;</x>')
    with pytest.raises(ParseError):
        parse_docx(buffer.getvalue())


def test_pdf_page_provenance():
    blocks = parse_pdf(make_pdf())
    assert blocks[0].locator == "pdf:page:1"
    assert "Demo page" in blocks[0].content


def test_pdf_blank_fails_closed():
    with pytest.raises(ParseError, match="OCR"):
        parse_pdf(make_pdf(None))


@pytest.mark.parametrize("suffix,raw,locator", [
    (".html", b"<p>Demo</p>", "html:line:1:block:1"),
    (".docx", make_docx("<w:p><w:r><w:t>Demo</w:t></w:r></w:p>"), "docx:body:1"),
    (".pdf", make_pdf(), "pdf:page:1"),
])
def test_ingestion_format_registry(tmp_path, suffix, raw, locator):
    path = tmp_path / f"test{suffix}"
    path.write_bytes(raw)
    metadata = SourceMetadata("demo", "1", None, "2026-12-12", "en",
                              "pending_verification", "not_enabled", True)
    store = tmp_path / "store"
    first = ingest(tmp_path, Path(path.name), store, metadata)
    assert first.spans[0].locator == locator
    assert first.review_status == "draft"
    assert ingest(tmp_path, Path(path.name), store, metadata) == first


def test_invalid_format_does_not_write(tmp_path):
    (tmp_path / "bad.docx").write_bytes(b"not a zip")
    metadata = SourceMetadata("demo", "1", None, "2026-12-12", "en",
                              "pending_verification", "not_enabled", True)
    with pytest.raises(IngestionError):
        ingest(tmp_path, Path("bad.docx"), tmp_path / "store", metadata)
    assert not (tmp_path / "store").exists()
