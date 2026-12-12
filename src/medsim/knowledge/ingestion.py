"""Immutable local source ingestion and line-level provenance.

Input and storage roots must be operator-controlled directories. This is a
local CLI, not an upload service; hostile concurrent filesystem mutations
are outside its trust boundary.
"""

import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import date
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal
from urllib.parse import urlsplit

from medsim.knowledge.parsers.base import ParseError
from medsim.knowledge.parsers.registry import parse_document

MAX_BYTES = 10 * 1024 * 1024
PARSER_VERSION = "markdown-lines-v1"
IDENTIFIER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}")


class IngestionError(ValueError):
    """Invalid, unsupported or conflicting source data."""


@dataclass(frozen=True)
class SourceMetadata:
    """Operator-supplied source metadata; never implies approval."""

    source_id: str
    version: str
    canonical_url: str | None
    acquired_at: str
    language: str
    license_status: Literal["pending_verification", "verified"]
    redistribution_status: Literal["pending_verification", "not_enabled", "permitted"]
    simulation_only: bool = False

    def validate(self) -> None:
        """Reject unsafe path components and incomplete provenance."""
        for value in (self.source_id, self.version):
            if not IDENTIFIER.fullmatch(value) or value in {".", ".."}:
                raise IngestionError("invalid source identifier or version")
        if not self.language.strip():
            raise IngestionError("language required")
        try:
            if date.fromisoformat(self.acquired_at).isoformat() != self.acquired_at:
                raise ValueError("noncanonical date")
        except ValueError as exc:
            raise IngestionError("acquired_at must be YYYY-MM-DD") from exc
        if self.license_status not in {"pending_verification", "verified"}:
            raise IngestionError("invalid license status")
        if self.redistribution_status not in {
            "pending_verification", "not_enabled", "permitted"
        }:
            raise IngestionError("invalid redistribution status")
        if self.redistribution_status == "permitted" and self.license_status != "verified":
            raise IngestionError("redistribution requires license verification")
        if not self.simulation_only and not self.canonical_url:
            raise IngestionError("external source URL required")
        if self.canonical_url:
            url = urlsplit(self.canonical_url)
            if (
                url.scheme not in {"https", "http"} or not url.hostname
                or url.username or url.password or url.query or url.fragment
                or any(char.isspace() for char in self.canonical_url)
            ):
                raise IngestionError("source URL must be credential-free HTTP(S)")


@dataclass(frozen=True)
class SourceSpan:
    """Exact decoded text and inclusive, one-based original line bounds."""

    unit_id: str
    start_line: int | None
    end_line: int | None
    content: str
    content_sha256: str


@dataclass(frozen=True)
class LocatedSpan(SourceSpan):
    """A structured span from a non-line-oriented source."""

    locator: str
    kind: str
    cells: tuple[str, ...]


@dataclass(frozen=True)
class ImportedDocument:
    """Immutable ingestion result, explicitly excluded from publication."""

    source: SourceMetadata
    sha256: str
    byte_size: int
    original_filename: str
    media_type: str
    parser_version: str
    raw_path: str
    review_status: str
    spans: tuple[SourceSpan, ...]


def _safe_path(root: Path, relative: Path) -> Path:
    """Require an existing or future path to remain under its trusted root."""
    if relative.is_absolute() or ".." in relative.parts:
        raise IngestionError("path must be relative and contained")
    target = root / relative
    resolved = target.resolve()
    if not resolved.is_relative_to(root):
        raise IngestionError("path escapes configured root")
    return target


def _write_once(path: Path, payload: bytes) -> None:
    """Atomically create a file; identical retries succeed, conflicts fail."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise IngestionError("symlink destination is not permitted")
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(payload)
    try:
        # 硬链接原子创建目标，禁止覆盖已有版本；临时文件位于同一文件系统。
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.is_symlink() or not path.is_file() or path.read_bytes() != payload:
                raise IngestionError("immutable artifact conflict") from None
    finally:
        temporary.unlink(missing_ok=True)


def _parse_spans(
    content: str, metadata: SourceMetadata, digest: str
) -> tuple[SourceSpan, ...]:
    """Preserve consecutive nonblank lines, including Markdown table rows.

    This intentionally is not a full Markdown AST or semantic chunker.
    Newline normalization is limited to the decoded span; raw bytes are kept.
    """
    spans: list[SourceSpan] = []
    block: list[str] = []
    start = 1

    def flush() -> None:
        if not block:
            return
        value = "\n".join(block)
        end = start + len(block) - 1
        content_hash = sha256(value.encode("utf-8")).hexdigest()
        identity = (
            f"{metadata.source_id}:{metadata.version}:{digest}:"
            f"{PARSER_VERSION}:{start}:{end}:{content_hash}"
        )
        spans.append(SourceSpan(
            sha256(identity.encode()).hexdigest(), start, end, value, content_hash
        ))
        block.clear()

    for number, line in enumerate(content.splitlines(), 1):
        if not line.strip():
            flush()
            continue
        if not block:
            start = number
        block.append(line)
    flush()
    if not spans:
        raise IngestionError("document contains no nonblank text")
    return tuple(spans)


def ingest(
    input_root: Path, relative_path: Path, storage_root: Path, metadata: SourceMetadata
) -> ImportedDocument:
    """Import a supported document as immutable draft data, without network access."""
    metadata.validate()
    source = _safe_path(input_root.resolve(strict=True), relative_path)
    extension = source.suffix.lower()
    if extension not in {".md", ".txt", ".pdf", ".docx", ".html", ".htm"}:
        raise IngestionError("unsupported source format")
    if not source.is_file():
        raise IngestionError("source is not a regular file")
    with source.open("rb") as handle:
        raw = handle.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise IngestionError("source exceeds size limit")
    digest = sha256(raw).hexdigest()
    if extension in {".md", ".txt"}:
        try:
            decoded = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise IngestionError("source must be UTF-8") from exc
        if "\x00" in decoded:
            raise IngestionError("binary content is not supported")
        spans = _parse_spans(decoded, metadata, digest)
        parser_version = PARSER_VERSION
        media_type = "text/markdown" if extension == ".md" else "text/plain"
    else:
        try:
            spec, blocks = parse_document(extension, raw)
        except ParseError as exc:
            raise IngestionError(str(exc)) from exc
        parser_version, media_type = spec.version, spec.media_type
        located = []
        for block in blocks:
            content_hash = sha256(block.content.encode("utf-8")).hexdigest()
            identity = json.dumps([
                metadata.source_id, metadata.version, digest,
                parser_version, block.locator, content_hash,
            ])
            located.append(LocatedSpan(
                sha256(identity.encode()).hexdigest(), None, None,
                block.content, content_hash, block.locator, block.kind, block.cells,
            ))
        spans = tuple(located)
    root = storage_root.resolve()
    raw_rel = Path("objects") / digest
    manifest_rel = Path("documents") / metadata.source_id / f"{metadata.version}.json"
    result = ImportedDocument(
        source=metadata, sha256=digest, byte_size=len(raw),
        original_filename=source.name,
        media_type=media_type,
        parser_version=parser_version, raw_path=raw_rel.as_posix(),
        review_status="draft", spans=spans,
    )
    payload = (json.dumps(asdict(result), ensure_ascii=False, sort_keys=True, indent=2)
               + "\n").encode("utf-8")
    raw_path = _safe_path(root, raw_rel)
    manifest_path = _safe_path(root, manifest_rel)
    # 先写内容寻址原件，再写版本清单；失败后可能留下可回收的孤立对象。
    _write_once(raw_path, raw)
    _write_once(manifest_path, payload)
    return result
