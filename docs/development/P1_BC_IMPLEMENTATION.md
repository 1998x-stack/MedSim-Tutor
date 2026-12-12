# P1-B/C implementation candidate

- Format adapters: UTF-8 HTML blocks and simple table rows, DOCX main-body paragraphs/headings and simple table rows, digitally born PDF page text with page locators. Markdown/TXT retain prior IDs and manifest shape.
- Parser limits: file 10 MiB, PDF 200 pages and stream/output bounds, DOCX document.xml 16 MiB; defusedxml rejects DTD/entities; no archive extraction or resource fetching. Limits are not a security sandbox. Only operator-controlled local inputs.
- HTML extraction normalizes whitespace; it is not a browser or full content-selection engine. DOCX excludes unsupported drawings, formulas, tracked changes, merged tables and other flagged content; headers/footers and ancillary parts not parsed. PDF does not reconstruct table structure, OCR or reading order; blank pages are rejected conservatively. Every output is draft. Actual medical sources must be manually audited.
- PostgreSQL: migration 0002, nine tables, versioned keys, draft-only constraint, synthetic/clinical isolation, immutable repository insertion, synthetic fixture validation.
- No teacher publication or clinical Q&A. No real medical file downloaded in this change.

## Reproduce

After locked dependency install and disposable database setup:
```bash
uv run --locked alembic upgrade head
uv run --locked python -m medsim.curriculum.cli
uv run --locked python -m medsim.curriculum.cli
uv run --locked pytest -q
# Only against a disposable migrated DB:
APP_ENV=test MEDSIM_TEST_POSTGRES=1 uv run --locked pytest -q tests/test_postgres_curriculum.py
```

Parser tests use generated PDF/DOCX/HTML, not medical accuracy evidence. CI must run actual PostgreSQL integration tests, including foreign-key failure and publication refusal. P1-A/B/C are candidates until latest CI. P0 local Ollama/Compose and P1 real-data/teacher review remain NOT RUN/BLOCKED.
