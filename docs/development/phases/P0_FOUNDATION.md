# P0 工程基础

任务：初始化仓库、Python 3.11/uv/FastAPI、配置、日志、LLM Provider、Postgres/Alembic、Compose、CI、单元测试、真实模型检查。当前只实现 LLM，其他 Provider 在对应阶段新增，避免空接口。

执行：uv sync --extra dev；生成并提交 uv.lock；后续 CI 使用 --locked；docker compose up -d db；alembic upgrade head、downgrade base、upgrade head；pytest；ruff；启动 API，验证 live/ready 正常与故障状态；本地 Ollama 运行 model-check，记录实际模型 digest/硬件/耗时。可选 OpenAI-compatible endpoint 对照。

Gate：全新环境、锁定依赖、迁移往返、CI、真实 LLM smoke 均通过；未运行明确 NOT RUN。不得把 mock 当作真实推理。生产鉴权不属于本阶段，API 仅回环或受控内网访问。
