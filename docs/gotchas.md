# Gotchas

- Ollama 原生 URL 与 OpenAI-compatible URL 不同，后者通常包含 /v1；不要重复拼接。
- 模型列表可达不代表推理可用；必须运行真实 completion。
- PostgreSQL 密码含特殊字符时使用 SQLAlchemy URL.create。
- 医学资料公开可读不表示可以再分发；来源清单是候选，并非已下载或已审核。
- 当前 P0 readiness 检查初始 migration revision；新增 migration 后应改为与预期 head 比较。
- uv.lock 尚未生成，依赖仍为版本范围，不能宣称可重复构建。
- 语音/检索/医学审核均 NOT RUN，非已完成项。

## 2026-12-12 CI first run

Push run 48931219447 installed dependencies but Ruff failed I001 (migration import order) and TRY004 (invalid provider payload type). Pytest and migration commands were skipped. Fix import order, raise/catch TypeError for non-object JSON and add regression case. Re-run CI; do not claim success until confirmed.

## P0 follow-up

Baseline 48bd9e6a12d2d1a1422c7e03ea7512723512081e: push #3 and PR #4 green, including PostgreSQL upgrade/downgrade/upgrade. Health listing previously accepted non-list containers and reused the 30s generation timeout; now strictly validates list and uses independent bounded timeout. Added regression tests; latest CI pending. Hosted CI lock candidate is not a committed lock until verified. Local sandbox cannot resolve PyPI and has no Ollama; real model remains NOT RUN.

CI run 48932045235 generated a public-PyPI uv.lock; locked sync and 18 tests passed (one Starlette TestClient deprecation warning). Commit the generated lock and require uv lock --check in CI, remove temporary lock export. Final locked CI pending; local real inference remains unverified.

## P1 initial CI

Run 48933658783 failed Ruff I001 on import ordering in ingestion.py and test_ingestion.py. Locked dependency check/install passed; tests and migration were skipped. Reordered imports without disabling any checks. Await new CI before claiming test success.

## P1-B/C

Run 48981581146 generated a new lock and installed pypdf/defusedxml successfully, then failed I001 in DOCX parser imports. Reorder imports, commit the genuine CI lock, and restore strict locked CI. PDF text extraction is not OCR/table reconstruction. DOCX ZIP bounds and defusedxml do not constitute a sandbox. Parser fixtures and PostgreSQL tests do not establish clinical accuracy. P0 local inference remains NOT RUN.

Run 48981876739: committed lock, Ruff and migration round trip passed; 54 tests passed, 2 failed. Initial insert used rowcount == 1 to distinguish insert from ON CONFLICT, which misclassified successful insert and skipped dependent rows. Switch to PostgreSQL RETURNING and test first insertion, duplicate insertion, dependent rows and cross-scope FK rejection. No skipped checks or reduced assertions.

## P1-D/E/F initial CI

Run 48982436368 failed migration 0003: shared SQLAlchemy MetaData let migration 0002 create future tables, causing DuplicateTable. Separate metadata for revision 0003, retain historical 0002. Run 48982591530 then failed Ruff I001/F811 due to direct fixture imports. Move shared fixtures into tests/conftest.py; keep PostgreSQL opt-in markers and all assertions. Latest CI pending.

## P2-C/D initial CI

Run 48988111630 failed Ruff F401 in test_rag.py (unused dataclasses.replace); now used in new wrong-source and post-retrieval content mutation regressions. Keep all checks. Runtime errors now make the benchmark CLI fail, preserving a report for inspection. Extractive known-fixture scores are not evidence of real LLM or semantic verification.
