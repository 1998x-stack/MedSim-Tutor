# 本地模型候选

| 功能 | Lite / 默认 | Standard / 对照 |
|---|---|---|
| LLM | Ollama qwen3.5:4b | qwen3.5:9b，按资源验证 |
| Embedding | BAAI/bge-m3 CPU | GPU BGE-M3 dense/sparse |
| Rerank | 默认关闭，实验比较 | BAAI/bge-reranker-v2-m3 |
| ASR | sherpa-onnx streaming Zipformer | FunASR Paraformer Streaming；Qwen3-ASR 对照 |
| VAD | Silero VAD | 同左 |
| TTS | sherpa-onnx VITS | CosyVoice3 0.5B |

来源：https://ollama.com/library/qwen3.5 ，https://huggingface.co/BAAI/bge-m3 ，https://huggingface.co/BAAI/bge-reranker-v2-m3 ，https://github.com/modelscope/FunASR ，https://github.com/k2-fsa/sherpa-onnx ，https://github.com/snakers4/silero-vad ，https://github.com/FunAudioLLM/CosyVoice 。

P0 只运行 LLM，其他模型逐阶段下载。所有候选需核验实际版本、许可证、文件哈希、硬件兼容性；不得假定 12–16GB GPU 可以同时常驻全部模型。Mac 采用 Ollama Metal + CPU 音频；Linux CPU 使用 ONNX。真实模型吞吐、质量、峰值内存尚未测试。OpenAI-compatible base URL 需要带 /v1；Ollama 原生 base URL 不带 /api。
