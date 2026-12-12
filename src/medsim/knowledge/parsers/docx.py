"""Extract main-body paragraphs and simple tables from DOCX without execution."""

import json
from io import BytesIO
from xml.etree.ElementTree import ParseError as XMLParseError
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from medsim.knowledge.parsers.base import ParsedBlock, ParseError

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MAX_XML_BYTES = 16 * 1024 * 1024


def _text(element) -> str:
    """Read paragraph run text, tabs and line breaks in document order."""
    parts = []
    for node in element.iter():
        if node.tag == W + "t":
            parts.append(node.text or "")
        elif node.tag == W + "tab":
            parts.append("\t")
        elif node.tag == W + "br":
            parts.append("\n")
    return "".join(parts)


def parse_docx(raw: bytes) -> list[ParsedBlock]:
    """Read bounded document.xml only; never extract ZIP files to disk."""
    try:
        with ZipFile(BytesIO(raw)) as archive:
            matches = [item for item in archive.infolist() if item.filename == "word/document.xml"]
            if len(matches) != 1 or matches[0].file_size > MAX_XML_BYTES:
                raise ParseError("missing, duplicate or oversized DOCX document.xml")
            with archive.open(matches[0]) as handle:
                xml = handle.read(MAX_XML_BYTES + 1)
            if len(xml) > MAX_XML_BYTES:
                raise ParseError("DOCX XML exceeds size limit")
        root = ElementTree.fromstring(xml, forbid_dtd=True)
    except (BadZipFile, RuntimeError, XMLParseError, DefusedXmlException) as exc:
        raise ParseError("invalid or unsafe DOCX") from exc
    body = root.find(W + "body")
    if root.tag != W + "document" or body is None:
        raise ParseError("invalid DOCX main body")
    # 不假装支持图片、公式、文本框、脚注及修订内容；发现时停止导入。
    unsupported = {"drawing", "pict", "object", "oMath", "oMathPara",
                   "footnoteReference", "endnoteReference", "ins", "del", "txbxContent",
                   "altChunk", "sdt", "fldSimple", "fldChar", "instrText"}
    if any(node.tag.rsplit("}", 1)[-1] in unsupported for node in body.iter()):
        raise ParseError("DOCX contains unsupported content requiring review")
    result = []
    for index, node in enumerate(body, 1):
        locator = f"docx:body:{index}"
        if node.tag == W + "p":
            value = _text(node)
            style = node.find(f"{W}pPr/{W}pStyle")
            kind = "heading" if style is not None and style.get(
                W + "val", ""
            ).lower().startswith("heading") else "paragraph"
            if value.strip():
                result.append(ParsedBlock(value, locator, kind))
        elif node.tag == W + "tbl":
            if any(child.tag in {W + "gridSpan", W + "vMerge", W + "hMerge"}
                   for child in node.iter()) or len(list(node.iter(W + "tbl"))) != 1:
                raise ParseError("merged or nested DOCX tables require review")
            for row_index, row in enumerate(node.findall(W + "tr"), 1):
                cells = tuple("\n".join(_text(p) for p in cell.findall(W + "p"))
                              for cell in row.findall(W + "tc"))
                if not cells:
                    raise ParseError("empty DOCX table row")
                result.append(ParsedBlock(
                    json.dumps(cells, ensure_ascii=False),
                    f"{locator}:row:{row_index}", "table_row", cells,
                ))
        elif node.tag != W + "sectPr":
            raise ParseError("unsupported DOCX body element")
    return result
