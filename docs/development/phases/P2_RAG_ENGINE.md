# P2 Reliable RAG

依赖：P1 工程 Gate；真实医学评测需已审核课程。实现：按语义/完整步骤/错误/规则分块；Parent-Child；BGE-M3 dense 与 sparse；Qdrant 索引及版本；RRF；可选 BGE rerank；课程/版本/租户权限过滤；Evidence Gate；逐项结论与引用映射；无依据或冲突拒答。

实验：关键词、dense、hybrid、hybrid+rerank、parent-child 五组使用同一冻结数据集。记录 Recall@10、MRR、覆盖、误拒答、P50/P95 延迟及资源。阈值通过独立验证集校准，相似度不等于事实支持。

安全：发布前再次检查权限和文档版本；证据必须在候选集合；禁止正文注入工具调用；验证失败或依赖故障 fail closed。索引需可重建，模型更换需重建且不可混用向量。

Gate：真实 embedding/LLM 运行；Recall@10 初期 >=90%；引用 ID 有效性 100%；关键拒答/跨课程越权测试零违规；教师人工验证医学结论，自动 judge 不替代审核。保存实验配置、原始输出、模型版本、耗时。
