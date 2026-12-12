"""Optional real BGE-M3 runtime, isolated from default service dependencies."""

from pathlib import Path

from medsim.retrieval.models import RetrievalError, Vector


class BgeM3:
    """Load a predownloaded local model; no automatic download or fake fallback."""

    dimension = 1024

    def __init__(self, model_path: Path, fingerprint: str, device: str = "cpu"):
        if not model_path.is_dir() or not fingerprint.strip():
            raise RetrievalError("local model directory and verified fingerprint required")
        try:
            from FlagEmbedding import BGEM3FlagModel
        except ImportError as exc:
            raise RetrievalError("install optional FlagEmbedding runtime first") from exc
        self.fingerprint = fingerprint
        self.model = BGEM3FlagModel(str(model_path.resolve()), use_fp16=False, devices=device)

    def encode(self, texts: list[str]) -> list[Vector]:
        """Encode dense and lexical weights; reject truncation instead of silently losing text."""
        tokenizer = self.model.tokenizer
        if any(len(tokenizer(text, truncation=False)["input_ids"]) > 8192 for text in texts):
            raise RetrievalError("BGE input exceeds context; chunk before indexing")
        output = self.model.encode(
            texts, batch_size=4, max_length=8192, return_dense=True,
            return_sparse=True, return_colbert_vecs=False,
        )
        result = [
            Vector(tuple(float(v) for v in dense), {int(k): float(v) for k, v in sparse.items()})
            for dense, sparse in zip(output["dense_vecs"], output["lexical_weights"], strict=True)
        ]
        for vector in result:
            vector.validate(self.dimension)
        return result
