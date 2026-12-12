# 本地部署

P0 后端运行在宿主机，Compose 只启动 PostgreSQL，避免 Mac 容器 GPU 限制及 host.docker.internal 歧义。不要公开暴露模型端口或数据库。先复制 .env.example，设置非空随机数据库密码；uv sync --extra dev；docker compose up -d db；uv run alembic upgrade head；启动 uvicorn。Ollama 安装后 pull qwen3.5:4b，使用 model-check 记录实际响应时延。首次拉取需网络、磁盘空间和模型许可确认。

后续 standard profile 再部署 Qdrant、Embedding、Rerank、ASR/TTS。真实部署需固定版本、锁依赖、限制并发、资源测量；P0 不提供生产认证或公网访问。
