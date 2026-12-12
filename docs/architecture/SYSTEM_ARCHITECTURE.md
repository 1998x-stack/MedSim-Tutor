# 系统架构

模块化单体，模型和数据库独立运行。FastAPI 接受 REST/SSE/WebSocket；LangGraph 执行受限 Tutor workflow；Pipecat 或独立 voice runtime 负责音频生命周期。PostgreSQL 保存业务事实，Qdrant 是可重建索引。前端 Next.js 在 P1 起渐进实现。

```mermaid
flowchart TD
 UI[Web / Simulator] --> API[FastAPI]
 API --> T[Teaching policy and Agent]
 API --> S[Training state and scoring]
 T --> R[Retrieval and evidence gate]
 R --> Q[(Qdrant)]
 T --> M[Model provider]
 API --> DB[(PostgreSQL)]
 API --> V[Voice runtime]
 V --> T
```

## 领域与信任边界
课程/场景/步骤/规则与版本；文档/版本/知识单元/引用与审核；训练会话/有序事件/报告；对话/消息/工具运行/Trace。所有课程事实固定到版本，索引过滤租户/课程/发布状态。模型输出不作为权限、评分、状态或来源 ID 的事实依据。事件幂等，服务端授权，考试模式在工具执行前后均检查。

## 交互
文本：输入 → 上下文 → 策略 → 检索/工具 → 证据判断 → 受控生成 → 校验 → 发布。语音使用同一 Agent，通过 turn_id 取消传播；未验证内容禁止播放。知识文档属于不可信输入，禁止将正文当成系统指令。

## 模块演进
P0 config/providers/health/migrations；P1 knowledge/curriculum；P2 retrieval/evaluation；P3 agent；P4 simulation；P5 voice；P6 web；P7 observability；P8 新课程；P9 deploy。不要一次性创建空模块。
