# MedSim-Tutor

本地优先、可追溯的医学模拟伴学系统。仅用于模拟教育，不提供真实患者诊疗建议。独立实现，不使用第三方私有代码。

## 当前状态

P0 工程基础（真实环境验收尚未完成）；P1-A/B/C 候选代码在堆叠 PR #2，P1-E/F/G 与 P2 尚未实施。当前 API 仅提供健康检查，不提供医学问答。参见 [交接](docs/AGENT_HANDOFF.md)。

## 本地开发

需要 Python 3.11、uv、Docker Compose；真实模型测试另需 Ollama。

```bash
cp .env.example .env
# 在 .env 设置随机、非空 POSTGRES_PASSWORD
uv sync --locked --extra dev
docker compose up -d db
uv run alembic upgrade head
uv run uvicorn medsim.main:app --host 127.0.0.1 --port 8000
```

访问 http://127.0.0.1:8000/docs；/health/live 检查进程；/health/ready 检查数据库及模型可达性。先在宿主机启动 Ollama，并执行 `ollama pull qwen3.5:4b`。

```bash
uv run ruff check .
uv run pytest
uv run python -m medsim.cli model-check
```

模型测试使用非医学问题，记录耗时，不将连通性当作医学能力验证。容器部署及模型详情见 [本地运行](docs/operations/LOCAL_DEPLOYMENT.md)。

## 设计导航

- [产品 PRD](docs/product/PRD.md)
- [系统架构](docs/architecture/SYSTEM_ARCHITECTURE.md)
- [数据源](docs/research/DATA_SOURCE_CATALOG.md)
- [模型方案](docs/research/MODEL_SELECTION.md)
- [P0–P9 路线](docs/development/ROADMAP.md)
- [P0](docs/development/phases/P0_FOUNDATION.md) / [P1](docs/development/phases/P1_DATA_ENGINEERING.md) / [P2](docs/development/phases/P2_RAG_ENGINE.md)
- [验收规则](docs/evaluation/ACCEPTANCE_GATES.md)

不提交模型权重、原始医疗文件、录音、真实患者数据或密钥。资料公开可读不代表可再分发。

## P1 数据工程（PR #2）

支持本地 Markdown/TXT、HTML、DOCX、数字 PDF 草稿导入；非完整 OCR/表格重建。运行迁移后使用 `uv run --locked python -m medsim.curriculum.cli` 导入原创合成课程；重复导入应无新增。参见 [实现与限制](docs/development/P1_BC_IMPLEMENTATION.md) 和 [领域数据模型](docs/architecture/DATA_MODEL_P1.md)。
