# P1-A / P1-B first slice

This stacked branch depends on P0 PR #1, but develops isolated offline data components while local LLM validation is pending. No release, merge to main, or Gate promotion is authorized by this implementation.

## Implemented

- SourceMetadata with immutable source/version, URL and license state validation.
- Local UTF-8 Markdown/text import, 10 MiB limit, no network.
- Content-addressed raw object (SHA256), atomic create-if-absent, immutable version manifest.
- Stable span IDs, inclusive original line numbers, content hash, parser version.
- Original synthetic nonclinical course and text fixture, explicitly simulation_only and draft.
- CLI and automated tests; no medical publication.

## Reproduce

```bash
uv sync --locked --extra dev
uv run --locked python -m medsim.knowledge.cli \
  --input-root data/demo --file knowledge/device_orientation.md \
  --storage-root data/runtime/ingestion --source-id demo-device-orientation \
  --version 1.0 --acquired-at 2026-12-12 --language zh-CN --simulation-only
uv run --locked pytest -q tests/test_ingestion.py
```

Repeat the same import: same digest and manifest. Changing bytes or metadata under the same version must fail; increment the version for an intentional update. Raw bytes are stored under objects/<sha256>; manifests under documents/<source_id>/<version>.json. Manifest content is draft only. Storage root must be trusted, local, not an adversarial concurrent filesystem; hard links required. Failed conflicting imports may leave unreferenced raw objects. No automatic garbage collection. Markdown blocks are contiguous nonblank lines, not a complete AST; table rows are preserved verbatim when contiguous. PDF/HTML explicitly unsupported; no OCR or silent text loss claim.

## Remaining

PDF/HTML parser adapters, structured table/heading semantics, relational schema and migrations, full course validation, role-based teacher review and publication, 50 golden cases, UI. Authorized real documents have not been downloaded or parsed. No clinical content is approved. No RAG index. P0 real local model and local Compose validation remain NOT RUN.

## Superseded limitations

The P1-B/C candidate adds PDF, HTML and DOCX adapters and relational persistence. See [P1-B/C implementation](P1_BC_IMPLEMENTATION.md) for current scope; the preceding unsupported-format description applies to the earlier P1-A slice only.
