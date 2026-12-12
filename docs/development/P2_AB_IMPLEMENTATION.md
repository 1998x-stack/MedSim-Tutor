# P2-A/B synthetic retrieval candidate

Stacked on P1 PR #2 (a64f43a, 66 tests); not a phase promotion. Current corpus is published synthetic material only. Medical retrieval is disabled. P0 local model, P1 real medical sources and teacher review still blocked.

## Design

- Exact course/version/simulation scope. PostgreSQL published snapshot is authoritative; Qdrant stores IDs, named dense/sparse vectors and release/model scope only, never text. Collection generation incorporates snapshot/revision/model fingerprint/dimension.
- BGE-M3 optional local runtime uses BGEM3FlagModel dense_vecs and lexical_weights, 1024 dense dimensions, no fallback. Separate environment installation needed, not part of application lock. Model path must be predownloaded and fingerprint must be verified by operator (weights/tokenizer/config/device settings). No real model test yet.
- BM25 baseline with CJK unigrams/bigrams; dense and sparse named channels; deterministic rank fusion with k=60 and top-30 candidates per channel. No reranker or parent-child chunking yet. Entire existing knowledge units indexed; reject overlong model input.
- Qdrant exact scoped count before search, expected point IDs and payload validation; collection not reused across release/model fingerprints. Build is retryable, old collections not automatically deleted. Concurrent creation may fail and require retry. Scope count is not a complete tamper audit. Database authority reloaded after search, revoke produces no evidence. Later answer publication must recheck immediately before output. Internal operator tool only, not learner/exam endpoint.
- No citation validator, calibrated evidence sufficiency or generated answers; ranking scores are not evidence support.

References: https://huggingface.co/BAAI/bge-m3 ; https://qdrant.tech/documentation/manage-data/vectors/ ; https://api.qdrant.tech/v-1-13-x/api-reference/search/query-points .

## Runtime

```bash
docker compose -f compose.yaml -f compose.retrieval.yaml up -d db qdrant
uv sync --locked --extra dev
uv run --locked alembic upgrade head
uv run --locked python -m medsim.curriculum.cli
```

A trusted local operator must separately submit/approve/publish the synthetic fixture using the review service. See local demo setup command in this branch. Keyword search needs no model. For BGE-M3 use a separate Python 3.11 environment with the installed app and FlagEmbedding runtime; record pip freeze, model revision and verified hashes. Do not silently modify application uv.lock. Use the local model directory and explicit fingerprint when building/searching. Qdrant image tag is pinned, not digest-pinned. Local real model and GPU performance NOT RUN.

## Evaluation

Run real PostgreSQL and Qdrant with deterministic test embeddings to validate transport and scope, separately from actual BGE quality. Golden keyword metrics are development evidence, not clinical quality or safety. P2-C requires independently calibrated evidence checks and final answer policy.

## Local explorer and demo

```bash
uv run --locked python -m medsim.retrieval.demo
uv run --locked python -m medsim.retrieval.cli search --mode keyword
EXPLORER_ENABLED=true uv run --locked uvicorn medsim.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/explorer. Read-only synthetic courses, draft document provenance and review history; no learner access or real medical data. Disabled by default and in production. Do not proxy, use forwarded client headers or bind publicly. HTML/JS uses textContent, no third-party scripts. This minimal same-origin UI intentionally has no Node toolchain; full React/Next UI planned later. No browser E2E yet.

Run `uv run --locked python -m medsim.evaluation.retrieval_benchmark` after synthetic publication. The report is stored at data/runtime/retrieval_keyword_report.json and uploaded by CI. Only 25 supported questions are scored; 25 policy/refusal cases are excluded until P2-C/P3. A tiny corpus can inflate Recall@10, so report Recall@1 and MRR too.
