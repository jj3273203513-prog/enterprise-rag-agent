# Enterprise RAG Agent 项目交接状态

> 状态快照日期：2026-06-11
> 当前分支：`main`
> 当前提交：`e448db9 初始化企业知识库 RAG Agent 项目`
> GitHub：<https://github.com/jj3273203513-prog/enterprise-rag-agent>

## 项目目标

本项目是一个企业知识库 RAG + Agent 问答系统，目标是让用户上传企业文档后，通过语义检索和大模型获得带引用来源的回答，并保存聊天历史、展示工具调用轨迹。

当前版本定位为可在 Windows 本地运行、可通过 Docker Compose 部署到 Linux 的 MVP。它已经覆盖文档上传、手动文字记忆、图片备注、敏感信息加密、统一检索、问答、引用、历史记录和基础工具调用，但尚未达到多租户、高可用、异步任务和完整安全治理的生产级标准。

## 技术栈

### 后端

- Python 3.10+
- FastAPI、Uvicorn
- Pydantic
- SQLAlchemy + SQLite
- LangChain Text Splitters
- Requests
- PyPDF、python-docx
- Pytest

### AI 与检索

- 默认 Embedding：智谱 `embedding-3`
- 默认 Embedding 维度：2048
- 默认 LLM：智谱 `glm-5.1`
- 默认向量库：Chroma
- 可选向量库：FAISS
- 预留向量库：Milvus，目前没有可用实现
- 离线测试：Mock Embedding + Mock LLM

### 前端

- React 18
- TypeScript
- Vite
- Axios
- React Router
- React Markdown
- 原生 CSS

### 部署与版本管理

- 后端 Dockerfile
- 前端多阶段 Dockerfile + Nginx
- Docker Compose
- GitHub 公开仓库，默认分支为 `main`

## 目录结构说明

详细逐文件说明见根目录 [README.md](../README.md) 的“项目结构”章节。开发时重点关注以下目录：

```text
enterprise-rag-agent/
├── README.md                    # 完整使用说明和逐文件目录说明
├── AGENTS.md                    # Codex 后续开发必须遵守的规则
├── TODO.md                      # 后续任务优先级
├── docs/
│   └── PROJECT_STATUS.md        # 当前项目交接状态
├── backend/
│   ├── app/
│   │   ├── routers/             # API 请求入口
│   │   ├── rag_service.py       # 严格 RAG 主流程
│   │   ├── agent_service.py     # 规则型 Agent 路由
│   │   ├── tools.py             # 三个可调用工具
│   │   ├── embeddings.py        # 智谱、本地和 Mock Embedding
│   │   ├── llm_client.py        # 智谱、兼容接口和 Mock LLM
│   │   ├── vectorstores.py      # Chroma、FAISS、Milvus 预留
│   │   ├── document_loader.py   # 文档解析
│   │   ├── text_splitter.py     # 文本切片
│   │   └── models.py            # SQLite ORM 模型
│   └── tests/                   # 后端自动化测试
└── frontend/
    └── src/
        ├── pages/               # 问答、上传、文档、历史页面
        ├── components/          # 聊天、引用、工具轨迹等组件
        └── api/client.ts        # Axios 客户端和接口类型
```

## 核心调用链

### 文档上传

```text
POST /api/documents/upload
→ routers/documents.py
→ document_loader.py
→ text_splitter.py
→ embeddings.py
→ vectorstores.py
→ SQLite documents 表
```

### 普通 RAG

```text
POST /api/chat/rag
→ routers/chat.py
→ RAGService.answer()
→ 向量检索
→ 分数过滤
→ build_rag_prompt()
→ GLM-5.1
→ 引用整理
→ 保存聊天历史
```

### Agent

```text
POST /api/chat/agent
→ AgentService.answer()
→ 正则和关键词判断
→ calculator / current_time / RAG
→ 合并答案、引用和 tool_trace
→ 保存聊天历史
```

## 已完成功能

### 后端与数据

- FastAPI 应用、CORS、启动时自动建表和 `/health`。
- SQLite 保存文档、聊天会话和聊天消息。
- SQLite 保存统一知识条目，支持文字、图片和 Fernet 加密敏感信息。
- 引用和工具轨迹以 JSON 字符串保存。
- 支持 TXT、Markdown、PDF、DOCX。
- PDF 按页解析并保留页码。
- 文本切片保留 metadata，并生成 `chunk_id` 和 `stable_id`。

### Embedding 与 LLM

- 默认调用智谱 `embedding-3`。
- 支持 Embedding 批量请求、结果排序和 L2 归一化。
- 默认调用智谱 `glm-5.1`。
- 支持 `LLM_THINKING_TYPE=enabled|disabled`。
- 保留本地 sentence-transformers、通用兼容 API 和 Mock 模式。
- Embedding 与 LLM 默认共用 `ZHIPU_API_KEY`，也可分别覆盖。

### 向量库

- Chroma 持久化写入、检索、按文档删除和统计。
- Chroma 余弦距离转换为统一相似度。
- Chroma 空集合遇到向量维度变化时会安全重建。
- Chroma 非空集合维度冲突时保护旧数据，不自动删除。
- FAISS 使用归一化内积检索，文本和 metadata 保存为 JSON。
- FAISS 删除文档时重建索引。
- Milvus 仅保留接口和明确错误提示。

### RAG 与 Agent

- 严格 RAG Prompt，要求只使用参考资料。
- 无检索结果时不调用 LLM，直接返回“根据当前资料无法确定”。
- 返回文件名、来源、页码、Chunk ID、分数和片段预览。
- Agent 当前支持三个工具：
  - `calculator`
  - `current_time`
  - `knowledge_base_search`
- Agent 支持计算、时间、知识库和混合问题。
- 工具调用轨迹结构化返回并保存。
- 文字记忆和图片备注复用现有向量库并参与 RAG。
- 统一搜索同时返回文件切片、文字、图片和敏感描述。
- 敏感明文不进入 searchable_text、Embedding、向量库或 LLM Prompt。
- 敏感搜索结果默认遮挡，只有独立 reveal 接口会按需解密。

### API 与前端

- 文档上传、列表和删除。
- 普通 RAG 问答和 Agent 问答。
- 历史会话列表、详情和删除。
- 工具列表和单工具测试。
- React 前端包含问答、上传、文档管理和历史记录页面。
- React 前端新增记忆中心，支持文字/敏感入库、图片入库和统一搜索。
- 文档管理已升级为知识库总览，分类展示文档、文字、图片和敏感记忆。
- 知识条目支持编辑和删除，编辑时同步替换向量。
- 图片入库支持点击选择、拖拽和 `Ctrl+V` 粘贴剪贴板截图。
- 支持 Markdown、引用卡片、工具轨迹、错误提示和响应式布局。
- 上传接口前端超时单独设置为 5 分钟。

### 测试与文档

- 当前后端测试共 27 项，最近一次运行全部通过。
- 前端 `npm run build` 最近一次运行通过。
- 测试覆盖基础 API、Prompt、切片、工具、智谱请求格式和 Chroma 维度迁移。
- 所有 Python 模块、类、函数、方法和测试均有中文 docstring。
- README 包含运行、配置、架构、API 和常见问题说明。

## 当前还没完成的功能

- 没有通用聊天或系统信息路由；当前 RAG 只回答知识库内容。
- 没有真正由 GLM Function Calling、LangChain Agent 或 LangGraph 驱动的工具选择。
- Agent 当前使用正则和关键词规则，扩展性有限。
- `knowledge_base_search` 的 Agent 路径实际直接调用 `RAGService`，工具轨迹是兼容展示，不是统一工具执行循环。
- 历史会话只做持久化，没有把历史消息送给 LLM，因此不是真正的多轮上下文。
- 没有流式输出。
- 文档解析、Embedding 和索引均在上传请求中同步完成，没有任务队列和真实索引进度。
- 没有 OCR，扫描版 PDF 无法提取文本。
- 没有文档增量更新、版本管理、重复文件检测和重新索引接口。
- 没有 BM25、混合检索、Reranker、查询改写和检索质量评测。
- Milvus 尚未实现。
- 没有用户登录、RBAC、多租户、知识库隔离、API 鉴权和限流。
- 没有 PostgreSQL、对象存储和生产级迁移脚本。
- 没有 CI/CD、前端单元测试、端到端浏览器测试。
- Docker 文件已提供，但当前开发机器未安装 Docker CLI，尚未在本机实际构建验证。

## 关键接口

| 方法 | 路径 | 主要行为 |
| --- | --- | --- |
| GET | `/health` | 后端健康检查 |
| POST | `/api/documents/upload` | 上传、解析、切片、向量化并保存文档 |
| GET | `/api/documents` | 获取文档列表 |
| DELETE | `/api/documents/{document_id}` | 删除文件、向量和文档记录 |
| POST | `/api/chat/rag` | 严格知识库 RAG 问答 |
| POST | `/api/chat/agent` | 规则型 Agent 问答 |
| GET | `/api/history/sessions` | 获取历史会话 |
| GET | `/api/history/sessions/{session_id}` | 获取会话消息 |
| DELETE | `/api/history/sessions/{session_id}` | 删除会话及消息 |
| GET | `/api/tools` | 获取工具及参数 Schema |
| POST | `/api/tools/test` | 手动执行指定工具 |
| POST | `/api/memories/text` | 普通文字记忆入库 |
| POST | `/api/memories/secret` | 敏感记忆加密入库 |
| POST | `/api/memories/image` | 图片备注入库 |
| GET | `/api/memories/search` | 统一搜索全部知识来源 |
| GET | `/api/memories/secret/{id}/reveal` | 按需解密敏感记忆 |
| GET | `/api/memories` | 获取知识条目总览列表 |
| PUT | `/api/memories/{id}` | 编辑知识条目并同步向量 |
| DELETE | `/api/memories/{id}` | 删除知识条目和相关持久化数据 |
| PUT | `/api/documents/{id}` | 修改上传文档显示名称 |

问答请求示例：

```json
{
  "question": "这个制度的报销标准是什么？",
  "session_id": null,
  "top_k": 5
}
```

## 启动命令

### 首次准备

在根目录执行：

```powershell
Copy-Item .env.example .env
```

如果 `.env` 已经存在，不要覆盖。当前本地 `.env` 包含真实密钥并被 Git 忽略。

### 启动后端

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

也可以不激活虚拟环境：

```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 启动前端

```powershell
cd frontend
npm install
npm run dev
```

访问地址：

- 前端：<http://127.0.0.1:5173>
- 后端：<http://127.0.0.1:8000>
- Swagger：<http://127.0.0.1:8000/docs>

### Docker

```bash
docker compose up --build
```

Docker 前端映射到 `3000`，后端映射到 `8000`。当前开发机器没有 Docker CLI，此命令尚未在本机实际验证。

## 测试命令

### 后端完整测试

```powershell
cd backend
.venv\Scripts\python -m pytest -q
```

### Python 语法检查

```powershell
cd backend
.venv\Scripts\python -m compileall -q app tests
```

### 前端类型检查和生产构建

```powershell
cd frontend
npm run build
```

### 建议的提交前检查

```powershell
cd backend
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m compileall -q app tests

cd ..\frontend
npm run build

cd ..
git status -sb
git diff --check
```

## 环境变量说明

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `APP_NAME` | `Enterprise RAG Agent` | FastAPI 应用名 |
| `BACKEND_HOST` | `0.0.0.0` | 后端监听地址 |
| `BACKEND_PORT` | `8000` | 后端端口 |
| `VECTOR_STORE` | `chroma` | `chroma`、`faiss` 或预留的 `milvus` |
| `CHROMA_DIR` | `./data/chroma` | Chroma 持久化目录 |
| `FAISS_DIR` | `./data/faiss` | FAISS 索引与 JSON 目录 |
| `MILVUS_URI` | `http://localhost:19530` | Milvus 预留地址 |
| `UPLOAD_DIR` | `./data/uploads` | 原始上传文件目录 |
| `MEMORY_IMAGE_DIR` | `./data/uploads/images` | 图片记忆原图目录 |
| `SQLITE_DB_PATH` | `./data/sqlite/app.db` | SQLite 数据库路径 |
| `MEMORY_SECRET_KEY` | 空 | Fernet 密钥；为空时禁用敏感记忆功能 |
| `ZHIPU_API_KEY` | 空 | 智谱 Embedding 与 LLM 默认共用密钥 |
| `ZHIPU_API_BASE` | 智谱通用 API | 智谱 API 根地址 |
| `EMBEDDING_PROVIDER` | `zhipu` | `zhipu`、`local`、`mock`、`api` |
| `EMBEDDING_MODEL` | `embedding-3` | Embedding 模型名 |
| `EMBEDDING_BATCH_SIZE` | `16` | 单批文本数，智谱最大为 64 |
| `EMBEDDING_DIMENSIONS` | `2048` | 智谱支持 256/512/1024/2048 |
| `EMBEDDING_API_KEY` | 空 | 单独覆盖 Embedding 密钥 |
| `EMBEDDING_API_BASE` | 智谱通用 API | 单独覆盖 Embedding 地址 |
| `LLM_PROVIDER` | `zhipu` | `zhipu`、`mock`、`openai_compatible` |
| `LLM_MODEL` | `glm-5.1` | LLM 模型名 |
| `LLM_API_KEY` | 空 | 单独覆盖 LLM 密钥 |
| `LLM_API_BASE` | 智谱通用 API | 单独覆盖 LLM 地址 |
| `LLM_TEMPERATURE` | `0.2` | 生成温度 |
| `LLM_THINKING_TYPE` | `enabled` | 智谱思考模式 |
| `CHUNK_SIZE` | `800` | 切片长度 |
| `CHUNK_OVERLAP` | `120` | 切片重叠长度 |
| `TOP_K` | `5` | 默认检索数量 |
| `SCORE_THRESHOLD` | `0.0` | 最低检索分数 |
| `FRONTEND_ORIGINS` | 本地端口列表 | CORS 白名单 |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | 前端请求后端的地址 |

## 重要设计决策

1. **严格 RAG 优先可靠性**
   没有检索结果时不调用 LLM，避免企业制度、合同等场景出现无依据回答。代价是系统信息和通用问题显得生硬。

2. **Agent 使用确定性规则**
   当前通过正则和关键词判断计算、时间和知识库意图，便于 Mock 模式和测试稳定运行，但并非模型自主工具调用。

3. **Embedding 统一 L2 归一化**
   智谱、本地和 Mock 向量最终按单位向量处理，使 Chroma 余弦距离与 FAISS 内积检索语义一致。

4. **Chroma 维度迁移保护数据**
   空集合维度冲突时可安全重建；非空集合绝不自动删除，必须人工确认重新索引。

5. **切片使用稳定 ID 幂等写入**
   `stable_id` 由来源、页码和正文生成，可用于 Chroma upsert 和重复切片识别。

6. **文档记录先 flush 再写向量**
   上传时先获得 SQLite 文档 ID，再将 `document_id` 放入向量 metadata，支持按文档删除。

7. **历史附加信息保存为 JSON**
   引用和工具轨迹保存在消息表文本字段中，适合 MVP，但不便复杂查询和统计。

8. **Provider 工厂使用进程级缓存**
   配置、Embedding、LLM 和向量库通过 `lru_cache` 复用。修改环境变量后必须重启后端。

9. **FAISS 文本旁路保存**
   FAISS 只负责向量索引，正文和 metadata 保存在 `chunks.json`，两者必须保持行号一致。

10. **中文注释和文档是项目规则**
    所有 Python 模块、类、函数和测试应保留中文 docstring，复杂逻辑使用中文行内注释。

## 已知问题

1. **普通 RAG 只能回答知识库问题**
   “你是什么模型”等系统问题会返回“根据当前资料无法确定”。后续应增加问题路由，但不能简单地让所有检索失败问题都降级为自由生成。

2. **Agent 不是真正的 Function Calling**
   关键词可能误判或漏判，工具扩展需要修改 `agent_service.py`。

3. **没有多轮上下文**
   `session_id` 只用于保存历史，先前消息不会进入 LLM Prompt。

4. **上传和删除跨存储不具备原子事务**
   SQLite、文件系统和向量库无法共享事务。例如向量写入成功后 SQLite 提交失败，理论上可能留下孤立向量；删除过程中也可能出现部分成功。

5. **同步索引会阻塞请求**
   大 PDF 的解析和多批 Embedding 都在上传请求内执行。前端超时已放宽到 5 分钟，但没有任务状态和断点恢复。

6. **扫描 PDF 不可用**
   当前没有 OCR。

7. **检索质量仍是基础版本**
   `SCORE_THRESHOLD` 默认 0.0，没有 Reranker 和混合检索，低相关片段可能进入 Prompt。

8. **单机持久化限制**
   SQLite、Chroma 和本地 FAISS 不适合多实例并发写入。

9. **安全能力不足**
   没有身份认证、权限隔离、上传大小限制、恶意文件扫描、审计和限流。

10. **测试覆盖不完整**
    没有前端测试、真实文件 API 集成测试、真实智谱在线测试、并发测试和失败补偿测试。

11. **Docker 未在当前机器实际验证**
    当前机器没有 Docker CLI。

12. **本地存在被忽略的运行数据**
    `.env`、`backend/data/`、`.venv`、`node_modules` 和 `dist` 均不进入 Git。不要因为 Git 看不到这些文件就认为可以删除。

13. **敏感内容 reveal 尚无用户权限控制**
    当前按本地单用户模式实现。部署到共享或公网环境前，必须为 reveal 接口增加登录、权限校验、审计和访问频率限制。

14. **图片只按备注检索**
    当前不做 OCR 或图片理解，图片中的文字和视觉内容不会自动参与检索。

## 下一步开发建议

建议严格按照根目录 [TODO.md](../TODO.md) 的优先级推进。

首要方向是增加安全的问题路由：

```text
系统信息问题 → 后端配置直接回答
企业知识问题 → 严格 RAG
计算/时间问题 → 工具
通用问题 → 可配置的通用 LLM，并明确标记无知识库引用
敏感或企业制度问题检索失败 → 仍然拒答或转人工
```

随后优先解决上传索引的任务化和跨存储一致性，再做多轮上下文、流式输出和检索质量提升。身份认证、多租户和 PostgreSQL/Milvus 迁移应在准备生产部署前完成。

## 当前 Git 状态

编写交接文档前：

- 分支：`main`
- 上游：`origin/main`
- 工作区：干净
- 最近提交：`e448db9 初始化企业知识库 RAG Agent 项目`
- 远程仓库：`https://github.com/jj3273203513-prog/enterprise-rag-agent.git`

本次交接文档修改完成后，`docs/PROJECT_STATUS.md`、`TODO.md` 和 `AGENTS.md` 将成为待提交变更。
