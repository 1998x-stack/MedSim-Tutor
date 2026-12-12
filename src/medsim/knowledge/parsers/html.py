"""Conservative HTML text extraction; never renders or fetches resources."""

import json
from html.parser import HTMLParser

from medsim.knowledge.parsers.base import ParsedBlock, ParseError, decode_text

BLOCK_TAGS = {"p", "div", "section", "article", "li", "pre", "blockquote", "br"}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
IGNORED = {"head", "script", "style", "template", "noscript"}


class BlockParser(HTMLParser):
    """Extract visible blocks and simple table rows with source-line locators."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[ParsedBlock] = []
        self.parts: list[str] = []
        self.start_line = 1
        self.heading = False
        self.ignored: list[str] = []
        self.cells: list[str] | None = None
        self.cell: list[str] | None = None
        self.row_line = 1

    def flush(self) -> None:
        """Store a nonempty text block."""
        value = " ".join("".join(self.parts).split())
        if value:
            self.blocks.append(ParsedBlock(
                value, f"html:line:{self.start_line}:block:{len(self.blocks) + 1}",
                "heading" if self.heading else "paragraph",
            ))
        self.parts.clear()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in IGNORED:
            self.ignored.append(tag)
        if self.ignored:
            return
        if tag == "tr":
            self.flush()
            if self.cells is not None:
                raise ParseError("nested or unclosed HTML table row")
            self.cells = []
            self.row_line = self.getpos()[0]
        elif tag in {"td", "th"}:
            if self.cells is None or self.cell is not None:
                raise ParseError("invalid HTML table cell")
            if any(key in {"rowspan", "colspan"} and value != "1" for key, value in attrs):
                raise ParseError("merged HTML table cells require review")
            self.cell = []
        elif self.cell is not None:
            if tag in BLOCK_TAGS:
                self.cell.append(" ")
        elif tag in BLOCK_TAGS or tag in HEADINGS:
            self.flush()
            self.heading = tag in HEADINGS

    def handle_endtag(self, tag: str) -> None:
        if self.ignored:
            if tag == self.ignored[-1]:
                self.ignored.pop()
            return
        if tag in {"td", "th"}:
            if self.cells is None or self.cell is None:
                raise ParseError("unmatched HTML table cell")
            self.cells.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr":
            if self.cells is None or self.cell is not None or not self.cells:
                raise ParseError("invalid HTML table row")
            values = tuple(self.cells)
            self.blocks.append(ParsedBlock(
                json.dumps(values, ensure_ascii=False),
                f"html:line:{self.row_line}:block:{len(self.blocks) + 1}",
                "table_row", values,
            ))
            self.cells = None
        elif self.cell is None and (tag in BLOCK_TAGS or tag in HEADINGS):
            self.flush()
            self.heading = False

    def handle_data(self, data: str) -> None:
        if self.ignored:
            return
        if self.cell is not None:
            self.cell.append(data)
        elif self.cells is None:
            if not self.parts:
                self.start_line = self.getpos()[0]
            self.parts.append(data)


def parse_html(raw: bytes) -> list[ParsedBlock]:
    """Parse UTF-8 HTML with explicit failures for unsupported table structure."""
    parser = BlockParser()
    parser.feed(decode_text(raw))
    parser.close()
    if parser.cells is not None or parser.ignored:
        raise ParseError("unclosed HTML structure")
    parser.flush()
    return parser.blocks
