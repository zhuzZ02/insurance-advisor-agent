# 保险商城与 AI 顾问

这是一个保险商城与智能顾问的技术框架。用户可以筛选演示产品、测算保费、提交演示订单，也可以与顾问流式对话、查看条款引用或确认保存推荐方案。

## 核心实现

- **Agent 编排** · LangGraph 按规则和上下文分发闲聊、保险咨询与推荐、理赔、人工转接和兜底五类意图。7 个 LangChain 工具调用产品、报价、方案、条款、保单与理赔业务。
- **条款检索** · MinerU 解析 PDF 后按章节生成父块与子块。Milvus 按产品过滤并混合召回稠密向量与 BM25，可启用 DashScope 重排。检索结果从 PostgreSQL 回查父章节并返回原文引用。
- **会话恢复** · PostgreSQL Checkpointer 持久化会话。FastAPI 通过 SSE 推送回复、引用和中断。用户批准后恢复方案保存，并按工具调用 ID 幂等写入。
- **商城演示** · FastAPI、异步 SQLAlchemy 和 PostgreSQL 提供产品、报价、方案、订单、保单和理赔 API。React、TypeScript 和 Ant Design 提供产品页、顾问对话和投保演示。

## 目录

| 路径 | 内容 |
| --- | --- |
| `backend/app/agents/` | 意图路由、工作流和业务工具 |
| `backend/app/rag/` | 条款解析、父子分块、混合检索和引用 |
| `backend/app/modules/` | API、服务、数据访问和模型 |
| `backend/app/infra/` | 数据库连接和会话检查点 |
| `backend/app/scripts/` | 数据库初始化、入库和离线流程验证 |
| `frontend/` | React 界面、Vite 和 Nginx 配置 |
| `compose.yaml`、`deploy/` | 本地依赖和 Milvus 重排配置模板 |

## 本地启动

准备 Python 3.14、uv、Node.js 20+ 和 Docker Compose。以下命令使用 PowerShell。

在仓库根目录复制配置，填写 `backend/.env` 中的 `DEEPSEEK_API_KEY`，并设置本地数据库和 MinIO 密码。

```powershell
Copy-Item backend/.env.example backend/.env
docker compose --env-file backend/.env up -d --wait
```

在一个终端启动后端。初始化命令会建立业务表，并加载 4 个虚构产品、演示费率和用户 ID `1`。

```powershell
cd backend
uv sync --locked
uv run --locked python -m app.scripts.init_db --seed-demo
uv run --locked python -m app.main
```

在另一个终端从仓库根目录启动前端。

```powershell
cd frontend
npm ci
npm run dev
```

访问 `http://localhost:5173` 并进入演示。可在意外险演示产品中用 30 岁、基础计划试算，再提交演示订单。顾问可以尝试「帮我推荐一份意外险方案」，随后要求保存并确认。API 文档位于 `http://127.0.0.1:8001/docs`。

本地网页使用演示用户并通过 `x-user-id` 传递身份。对外部署时，应由认证网关覆盖该请求头，再将已验证的用户 ID 转发至后端。

### 导入条款与启用重排

运行 `ollama pull qwen3-embedding:0.6b` 并启动 Ollama。在 `backend/.env` 填写 `MINERU_TOKEN`，把有权使用的演示 PDF 放入 `backend/data/raw/kb/`。文件名须和产品记录的 `clause_name` 一致，例如产品 1 使用 `demo-accident.pdf`。从 `backend/` 运行以下命令导入单个产品对应的条款。

```powershell
uv run --locked python -m app.scripts.ingest_rag --product-id 1
```

如需 DashScope 重排，从仓库根目录复制 `deploy/milvus/user.yaml.example` 为 `deploy/milvus/user.yaml` 并填入本地 API Key，将后端 `RAG_ENABLE_RERANK` 设为 `true`，再用附加的 Compose 配置启动。

```powershell
docker compose --env-file backend/.env -f compose.yaml -f compose.rerank.yaml up -d --wait
```

## 离线验证

在 `backend/` 运行 `uv run --locked python -m app.scripts.check_chat_workflows`。脚本通过 ASGI 接口、脚本模型和内存检查点验证 9 条流程，包括条款引用与历史回显、方案批准与拒绝，以及故障重试。在 `frontend/` 运行 `npm run build` 检查类型和生产构建。
