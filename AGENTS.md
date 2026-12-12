# Engineering instructions

- 先读 README、docs/AGENT_HANDOFF.md、对应 Phase Spec 和 gotchas。
- 每个阶段独立 PR；先测试再修复，禁止跳过测试或伪造绿灯。
- Python 3.11、uv、类型注解、Google 风格 DocString、关键逻辑中文注释；保持模块清晰，避免无意义占位。
- 所有模型可配置；禁止硬编码密钥、真实患者数据、未授权资料。
- 确定性规则负责权限、评分与状态；LLM 负责解释，不得覆盖业务事实。
- 任何正式医学知识必须经审核；合成数据显式标记。测试不能证明临床安全。
- 每阶段记录命令、环境、输出、失败与 NOT RUN；真实模型与 mock 分开；Gate 未通过不得宣布阶段完成。
