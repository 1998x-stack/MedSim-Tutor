# P2-C/D conservative synthetic RAG candidate

Baseline 0826cc2 (80 tests, real Qdrant with fixture vectors). This is an extractive engineering baseline, not a clinically safe or general claim-level entailment engine. Only demo-device-orientation v1.0 is supported. Policy is a narrow authored topic/qualifier rule set, with all assessment requests denied before dependency calls. It is not robust general prompt-injection detection. The known 50-case fixture was visible during implementation; even the group-separated holdout is not blind. Do not claim generalization.

## Design

- Lossless deterministic child windows prefer sentence/line boundaries, retain exact parent offsets/IDs; simple Markdown tables kept intact. Parent-child keyword ranking collapses child hits back to authoritative parents. This is structural chunking, not learned semantic chunking. Dense/sparse Qdrant still indexes whole units; vector child indexing and context expansion remain pending.
- Optional local FlagReranker adapter for BAAI/bge-reranker-v2-m3; raw scores only used for ordering. Reject overlong pairs; no mock fallback. Model revision/fingerprint and separate environment must be recorded by operator.
- Evidence gate narrows candidates using fixed demo structural anchors and length limit. Ranking scores are not support probabilities. It does not establish semantic sufficiency for arbitrary questions; unknown qualifiers can evade heuristic checks.
- Structured LLM selection with separate system/user messages, strict completion status and JSON schema. The model returns at most one candidate ID. No generated prose is exposed. Output is canonical full unit text with source/version/locator/hash; revalidate release revision/digest and exact unit after generation. Empty, unknown or malformed selections fail closed. No tools, no stream, no learner-facing HTTP API.
- Extractive baseline has no LLM; explicit --backend llm requires actual model. On failure no implicit fallback. OpenAI-compatible backend must support strict response_format JSON schema; provider-specific deviations require explicit adapter and test.
- Benchmark all 50 synthetic cases, report expected behavior, actual IDs, latency and per-split counts. CI uses extractive backend only. Real inference, dense/sparse/hybrid quality, reranker quality and full clinical evidence calibration NOT RUN.

## Local run

After P2-A/B setup and demo publication:

```bash
uv run --locked python -m medsim.rag.cli ask --backend extractive
uv run --locked python -m medsim.rag.cli benchmark --backend extractive --mode keyword
uv run --locked python -m medsim.rag.cli benchmark --backend extractive --mode parent_keyword
# Start configured local model before invoking actual LLM:
uv run --locked python -m medsim.rag.cli ask --backend llm
uv run --locked python -m medsim.rag.cli benchmark --backend llm --mode keyword
```

For vector/reranker modes use a separate pinned local model environment, existing release collection and explicit model paths/fingerprints; CLI flags --model-path --fingerprint --reranker-path --reranker-fingerprint --device. Actual model dependencies are not locked in the application environment. Reports go to data/runtime/rag_*_report.json. Compare quality, not only completion; policy leakage is a hard failure. UI playground deferred; local CLI only.

Remaining P2 gate: blind held-out data, actual model inference and ablations, child-vector indexing, semantic claim verification, real document and teacher review, qualified authentication, and P0 local runtime. Do not promote phase or merge drafts.

Additional hardening: topic anchors must belong to the original demo source ID/version, not a second linked document. Benchmark exits nonzero for runtime errors or policy evidence leaks; quality misses are recorded independently.
