# Enterprise RAG Agent

一个可本地运行、可容器化部署的企业知识库 RAG + Agent 问答系统。项目包含 FastAPI 后端、React 管理界面、文档解析、手动文字记忆、图片备注、敏感信息加密、统一语义检索、结构化引用、SQLite 历史记录以及计算器/时间/知识库检索工具。

默认使用智谱 `Embedding-3` 生成向量，并使用 `GLM-5.1` 完成 RAG 回答。Embedding 与 LLM 共用一个 `ZHIPU_API_KEY`。没有 API Key 时仍可切换到 Mock 模式，离线跑通上传、索引、检索、引用、历史记录和工具调用。

## 系统架构

```mermaid
flowchart LR
    UI[React + Vite] --> API[FastAPI]
    API --> Parser[PDF / DOCX / TXT / MD Parser]
    Parser --> Splitter[LangChain Text Splitter]
    Splitter --> Embed[Embedding Service]
    Embed --> Vector[(Chroma / FAISS)]
    API --> RAG[RAG Service]
    API --> Agent[Agent Service]
    RAG --> Vector
    RAG --> LLM[智谱 GLM-5.1]
    Agent --> Tools[Calculator / Time / KB Search]
    API --> DB[(SQLite History)]
```

### RAG 流程

```text
文档上传
↓
文档解析
↓
文本切片
↓
Embedding
↓
向量入库 Chroma / FAISS / Milvus
↓
用户提问
↓
问题向量化
↓
Top-K 检索
↓
Prompt 构造
↓
LLM 生成
↓
答案 + 引用来源 + 历史记录
```

### Agent 流程

```text
用户问题
↓
意图判断
↓
选择工具
↓
工具调用
↓
知识库检索 / 计算器 / 时间工具
↓
结果汇总
↓
答案 + 引用 + 工具轨迹
```

Agent MVP 使用确定性意图判断，避免 Mock LLM 无法可靠输出工具参数：

- 包含数学表达式及“计算、等于、多少、加减乘除”等词时调用 `calculator`。
- 包含“现在、今天、时间、几点、日期”时调用 `current_time`。
- 其他问题调用 `knowledge_base_search` 并进入 RAG。
- 混合问题可同时调用知识库和计算器/时间工具。

### 记忆入库与统一搜索

“记忆中心”支持普通文字、图片备注和敏感信息三种来源。文字正文会直接参与检索；图片只使用标题、备注和标签检索，不做 OCR；敏感明文使用 Fernet 加密保存，只有标题、备注、标签和安全提示参与检索。

敏感明文不会写入向量库，不会发送给 Embedding 或 LLM，也不会出现在普通搜索结果中。用户必须二次确认后，通过独立 reveal 接口解密查看。

## 项目结构

```text
enterprise-rag-agent/
├── README.md                        # 项目介绍、启动方式、配置说明和使用文档
├── AGENTS.md                        # 项目协作约定，包括中文代码注释规范
├── .env.example                     # 环境变量模板，包含智谱、向量库和数据库配置
├── .gitignore                       # Git 忽略规则，排除密钥、依赖和运行数据
├── docker-compose.yml               # 编排后端、前端及持久化目录的 Docker 服务
│
├── backend/                         # FastAPI 后端项目
│   ├── Dockerfile                   # 构建后端 Python 容器镜像
│   ├── requirements.txt             # 后端运行和测试所需的 Python 依赖
│   │
│   ├── data/                        # 后端运行数据目录，不存放业务代码
│   │   ├── uploads/                 # 保存用户上传的原始文档
│   │   ├── chroma/                  # 保存 Chroma 数据库及向量索引
│   │   ├── faiss/                   # 保存 FAISS 索引和切片 metadata JSON
│   │   └── sqlite/                  # 保存文档记录和聊天历史 SQLite 数据库
│   │
│   ├── app/                         # 后端应用主包
│   │   ├── __init__.py              # 标识 app 为 Python 包
│   │   ├── main.py                  # 创建 FastAPI 应用、配置 CORS、注册路由和生命周期
│   │   ├── config.py                # 读取环境变量并统一管理模型、路径和检索配置
│   │   ├── database.py              # 创建 SQLAlchemy 引擎、会话工厂和初始化数据库
│   │   ├── models.py                # 定义文档、聊天会话和聊天消息 ORM 数据表
│   │   ├── schemas.py               # 定义 API 请求、响应、引用和工具轨迹模型
│   │   ├── document_loader.py       # 解析 TXT、Markdown、PDF 和 DOCX 文档
│   │   ├── text_splitter.py         # 文本切片并生成 chunk_id 和 stable_id
│   │   ├── embeddings.py            # 调用智谱 Embedding-3 或其他向量模型
│   │   ├── vectorstores.py          # 封装 Chroma、FAISS 和预留 Milvus 统一接口
│   │   ├── llm_client.py            # 调用智谱 GLM-5.1 或 Mock/兼容对话模型
│   │   ├── rag_service.py           # 执行向量检索、构造 Prompt、生成答案和引用
│   │   ├── agent_service.py         # 判断工具意图并协调计算器、时间和知识库 RAG
│   │   ├── tools.py                 # 定义计算器、当前时间和知识库检索工具
│   │   ├── history_service.py       # 创建会话、保存问答并序列化历史消息
│   │   ├── memory_crypto.py         # 使用 Fernet 加密和解密敏感记忆
│   │   ├── memory_service.py        # 统一处理文字、图片、敏感记忆和搜索
│   │   │
│   │   └── routers/                 # FastAPI 接口路由
│   │       ├── __init__.py          # 标识 routers 为 Python 子包
│   │       ├── documents.py         # 文档上传、文档列表和文档删除接口
│   │       ├── chat.py              # 普通 RAG 和 Agent 问答接口
│   │       ├── history.py           # 历史会话列表、详情和删除接口
│   │       ├── memories.py          # 记忆入库、统一搜索和敏感内容解密接口
│   │       └── tools.py             # 工具列表和单工具测试接口
│   │
│   └── tests/                       # Pytest 后端自动化测试
│       ├── test_api.py              # 测试健康检查和工具 API
│       ├── test_prompt.py           # 测试 RAG Prompt 的规则和引用格式
│       ├── test_splitter.py         # 测试文本切片及 metadata/稳定 ID
│       ├── test_tools.py            # 测试计算器安全性和时间工具
│       ├── test_vectorstores.py     # 测试 Chroma 维度迁移和旧数据保护
│       └── test_zhipu_clients.py    # 测试 Embedding-3 与 GLM-5.1 请求格式
│
└── frontend/                        # React + Vite 前端项目
    ├── Dockerfile                   # 构建前端资源并通过 Nginx 提供静态服务
    ├── nginx.conf                   # 配置 SPA 路由回退和静态文件服务
    ├── package.json                 # 定义前端依赖及开发、构建、预览命令
    ├── package-lock.json            # 锁定 npm 依赖版本，保证安装结果一致
    ├── index.html                   # Vite HTML 入口和 React 根节点
    ├── vite.config.ts               # 配置 Vite、React 插件和开发服务器端口
    ├── tsconfig.json                # TypeScript 根配置及子配置引用
    ├── tsconfig.app.json            # React 浏览器端源码的 TypeScript 配置
    ├── tsconfig.node.json           # Vite 配置文件的 TypeScript 配置
    │
    └── src/                         # React 前端源码
        ├── vite-env.d.ts            # 声明 Vite 客户端类型和 import.meta.env
        ├── main.tsx                 # 挂载 React 应用并初始化浏览器路由
        ├── App.tsx                  # 定义页面路由和默认跳转规则
        │
        ├── api/
        │   └── client.ts            # 创建 Axios 客户端并定义前后端数据类型
        │
        ├── components/
        │   ├── Layout.tsx           # 提供侧边导航、顶部标题和页面内容布局
        │   ├── ChatBox.tsx          # 问题输入、RAG/Agent 模式和 Top-K 控件
        │   ├── MessageBubble.tsx     # 渲染用户/助手消息及 Markdown 内容
        │   ├── ReferenceList.tsx    # 展示文件、页码、相似度和片段引用卡片
        │   ├── ToolTrace.tsx        # 展示 Agent 工具调用的输入输出轨迹
        │   └── UploadPanel.tsx      # 提供文件选择、拖放和文件信息展示
        │
        ├── pages/
        │   ├── ChatPage.tsx         # 知识库问答页面及会话状态管理
        │   ├── UploadPage.tsx       # 文档上传、进度和索引结果页面
        │   ├── DocumentsPage.tsx    # 文档列表、统计、刷新和删除页面
        │   ├── HistoryPage.tsx      # 历史会话列表及消息详情页面
        │   └── MemoriesPage.tsx     # 文字/图片记忆入库和统一搜索页面
        │
        └── styles/
            └── main.css             # 全局企业级样式、聊天样式和响应式布局
```

说明：

- `.venv/`、`node_modules/`、`dist/`、`__pycache__/` 和 `*.tsbuildinfo` 属于环境、依赖或构建产物，因此没有列入源码结构。
- `backend/data/` 下的 `.gitkeep` 只用于让空目录能够被 Git 跟踪，没有业务逻辑。
- 初学者阅读后端代码时，建议按照 `routers → service → vectorstores/llm_client → models` 的顺序理解一次完整请求。

## Windows 本地启动

要求：Python 3.10+、Node.js 18+，以及一个智谱开放平台 API Key。

### 1. 准备环境变量

在项目根目录执行：

```powershell
Copy-Item .env.example .env
```

编辑 `.env`，填入智谱 API Key：

```dotenv
ZHIPU_API_KEY=your-zhipu-api-key
```

需要使用敏感记忆时，还必须生成 Fernet 密钥：

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

将输出写入 `.env`：

```dotenv
MEMORY_SECRET_KEY=生成的Fernet密钥
```

密钥丢失后已加密内容无法恢复。不要提交 `.env`，也不要在已有敏感数据时随意更换密钥。

其余默认配置已经指向智谱通用 API：

```dotenv
ZHIPU_API_BASE=https://open.bigmodel.cn/api/paas/v4
EMBEDDING_PROVIDER=zhipu
EMBEDDING_MODEL=embedding-3
EMBEDDING_DIMENSIONS=2048
LLM_PROVIDER=zhipu
LLM_MODEL=glm-5.1
LLM_THINKING_TYPE=enabled
```

完全离线或希望先快速验收时，可临时设置：

```dotenv
EMBEDDING_PROVIDER=mock
LLM_PROVIDER=mock
```

Mock Embedding 是确定性轻量向量，仅适合流程演示和测试；正式检索请使用默认智谱 `Embedding-3`。

### 2. 启动后端

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

访问：

- 健康检查：<http://127.0.0.1:8000/health>
- Swagger API：<http://127.0.0.1:8000/docs>

若 PowerShell 禁止激活脚本，可只对当前用户执行：

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

也可不激活，直接使用 `.venv\Scripts\python -m uvicorn app.main:app ...`。

### 3. 启动前端

打开另一个 PowerShell：

```powershell
cd frontend
npm install
npm run dev
```

访问 <http://127.0.0.1:5173>。

## 使用说明

### 上传文档

1. 打开“文档上传”。
2. 选择 `.pdf`、`.docx`、`.txt` 或 `.md`。
3. 点击“上传并建立索引”。
4. 成功结果会显示 `document_id` 和 `chunk_count`。

PDF 按页解析并保留页码；DOCX 按非空段落组合；TXT/Markdown 使用 UTF-8 读取。每个切片保留 `source`、`file_name`、`file_type`、`chunk_id`、`stable_id` 和 `document_id`。

### 普通 RAG 问答

1. 打开“知识库问答”。
2. 选择“普通 RAG”并设置 Top-K。
3. 输入问题并发送。

检索不到任何内容时，后端不会调用 LLM，直接返回“根据当前资料无法确定”。

### Agent 问答

切换到“Agent”后可尝试：

```text
12+8 等于多少
现在几点
总结知识库里 LangChain 的学习路线，并告诉我 12+8 等于多少
```

回答下方会显示结构化工具名称、输入和输出。

### 引用与历史记录

- 每条 RAG 回答下方显示文件名、页码、Chunk ID、相似度和片段预览。
- “历史记录”保存用户问题、助手回答、引用和工具轨迹。
- 删除会话会级联删除该会话的消息。
- 删除文档会删除原文件、数据库记录，并尽量同步删除 Chroma/FAISS 中对应向量。

### 文字、图片和敏感记忆

打开“记忆中心”：

1. 在“文字记忆入库”中填写标题、正文和标签。
2. 勾选“作为敏感信息加密保存”后，正文改走敏感记忆接口。
3. 图片可点击选择、拖拽上传，也可在页面直接按 `Ctrl+V` 粘贴微信截图、系统截图等剪贴板图片。
4. 为图片填写标题、备注和标签后提交入库。
5. 使用“统一知识搜索”同时检索上传文件、文字记忆、图片备注和敏感信息描述。
6. 图片结果可点击查看大图；敏感结果默认显示星号，确认后才解密展示。

“知识库总览”会分别展示上传文档、文字记忆、图片记忆和敏感记忆，并提供分类筛选、编辑和删除。文字、图片备注和敏感描述编辑后会同步替换向量；敏感正文只有明确填写新内容时才会重新加密替换。删除图片记忆时会同时删除数据库记录、向量和本地图片原文件。

账号、密码、Token、API Key、私钥和许可证密钥等内容不应存入普通文字或上传文档，应使用敏感记忆。图片当前不会做 OCR，因此截图中的文字不会进入向量库，但原图仍应按敏感文件妥善保护。

## 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `APP_NAME` | `Enterprise RAG Agent` | FastAPI 应用名 |
| `VECTOR_STORE` | `chroma` | `chroma` / `faiss` / `milvus` |
| `CHROMA_DIR` | `./data/chroma` | Chroma 持久化目录 |
| `FAISS_DIR` | `./data/faiss` | FAISS 索引和 JSON 目录 |
| `MILVUS_URI` | `http://localhost:19530` | Milvus 地址 |
| `UPLOAD_DIR` | `./data/uploads` | 上传文件目录 |
| `MEMORY_IMAGE_DIR` | `./data/uploads/images` | 图片记忆原图目录 |
| `SQLITE_DB_PATH` | `./data/sqlite/app.db` | SQLite 路径 |
| `MEMORY_SECRET_KEY` | 空 | Fernet 密钥；为空时禁用敏感记忆入库和解密 |
| `ZHIPU_API_KEY` | 空 | 智谱 API Key，Embedding 和 LLM 共用 |
| `ZHIPU_API_BASE` | 智谱通用 API | `https://open.bigmodel.cn/api/paas/v4` |
| `EMBEDDING_PROVIDER` | `zhipu` | `zhipu` / `local` / `mock` / `api` |
| `EMBEDDING_MODEL` | `embedding-3` | 向量模型名 |
| `EMBEDDING_BATCH_SIZE` | `16` | 批量向量化大小 |
| `EMBEDDING_DIMENSIONS` | `2048` | Embedding-3 维度：256/512/1024/2048 |
| `EMBEDDING_API_BASE` | 智谱通用 API | 可单独覆盖 Embedding 地址 |
| `EMBEDDING_API_KEY` | 空 | 可单独覆盖 Embedding Key |
| `LLM_PROVIDER` | `zhipu` | `zhipu` / `mock` / `openai_compatible` |
| `LLM_API_BASE` | 智谱通用 API | 可单独覆盖 LLM 地址 |
| `LLM_API_KEY` | 空 | 可单独覆盖 LLM Key |
| `LLM_MODEL` | `glm-5.1` | 智谱文本模型名 |
| `LLM_TEMPERATURE` | `0.2` | 生成温度 |
| `LLM_THINKING_TYPE` | `enabled` | `enabled` / `disabled` |
| `CHUNK_SIZE` | `800` | 切片字符数 |
| `CHUNK_OVERLAP` | `120` | 相邻切片重叠字符数 |
| `TOP_K` | `5` | 默认检索数量 |
| `SCORE_THRESHOLD` | `0.0` | 最低相似度 |
| `FRONTEND_ORIGINS` | 本地 5173/4173/3000 | CORS 白名单，逗号分隔 |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | 前端后端地址 |

## 智谱 GLM-5.1 配置

编辑根目录 `.env`：

```dotenv
ZHIPU_API_KEY=your-zhipu-api-key
ZHIPU_API_BASE=https://open.bigmodel.cn/api/paas/v4
LLM_PROVIDER=zhipu
LLM_MODEL=glm-5.1
LLM_TEMPERATURE=0.2
LLM_THINKING_TYPE=enabled
```

程序会请求 `https://open.bigmodel.cn/api/paas/v4/chat/completions`。`enabled` 开启 GLM-5.1 深度思考，`disabled` 关闭深度思考以降低简单问答延迟。知识库问答保留较低的 `temperature=0.2`，使答案更稳定。

Mock LLM 固定返回流程跑通提示，但检索结果和结构化引用仍是真实生成的。

## 智谱 Embedding-3 配置

```dotenv
ZHIPU_API_KEY=your-zhipu-api-key
EMBEDDING_PROVIDER=zhipu
EMBEDDING_API_BASE=https://open.bigmodel.cn/api/paas/v4
EMBEDDING_MODEL=embedding-3
EMBEDDING_BATCH_SIZE=16
EMBEDDING_DIMENSIONS=2048
```

Embedding-3 单次最多接受 64 条文本，项目会按 `EMBEDDING_BATCH_SIZE` 自动分批。返回向量会在本地做 L2 归一化，以统一 Chroma 和 FAISS 的余弦相似度行为。

Embedding-3 支持 256、512、1024、2048 维，默认使用官方默认值 2048。降低维度可减少存储和检索成本，但必须重新建立全部文档索引。

> 从 BGE、Mock 或其他 Embedding 切换到 Embedding-3 后，请删除旧 Chroma/FAISS 索引并重新上传文档，不能混用不同模型或不同维度的向量。

智谱官方资料：

- [Embedding-3 模型说明](https://docs.bigmodel.cn/cn/guide/models/embedding/embedding-3)
- [文本嵌入 API](https://docs.bigmodel.cn/api-reference/模型-api/文本嵌入)
- [GLM-5.1 模型说明](https://docs.bigmodel.cn/cn/guide/models/text/glm-5.1)
- [智谱 API 使用概述](https://docs.bigmodel.cn/cn/api/introduction)

### 可选：恢复本地 Embedding

项目仍保留 sentence-transformers 后备支持：

```dotenv
EMBEDDING_PROVIDER=local
EMBEDDING_MODEL=BAAI/bge-small-zh-v1.5
```

## 切换向量库

### Chroma（默认）

```dotenv
VECTOR_STORE=chroma
```

Chroma 同时管理向量、文本、metadata，支持 metadata 条件删除，适合本项目默认的单机持久化场景。

### FAISS

```dotenv
VECTOR_STORE=faiss
```

本实现使用 `IndexFlatIP` 保存归一化向量，文本和 metadata 单独保存在 `data/faiss/chunks.json`。删除文档时会重建索引。

| 项目 | Chroma | FAISS |
| --- | --- | --- |
| 数据管理 | 向量、文本、metadata 一体化 | 主要负责向量索引 |
| metadata 过滤 | 原生支持 | 需要应用层实现 |
| 持久化 | PersistentClient | index 文件 + JSON |
| 适用场景 | 快速搭建知识库 | 轻量、高性能本地检索 |

### Milvus

`MilvusVectorStoreService` 已保留统一接口和配置入口，但 MVP 未定义生产 collection schema，选择 `VECTOR_STORE=milvus` 会返回明确提示，不会影响 Chroma/FAISS 启动。

后续启用步骤：

1. 部署 Milvus Standalone 或集群并安装 `pymilvus`。
2. 定义主键、向量、文本、JSON metadata 字段及向量维度。
3. 在 `MilvusVectorStoreService` 中实现建表、insert、search、delete 和 stats。
4. 将 Milvus 服务加入 `docker-compose.yml`。

## Docker 启动

根目录执行：

```bash
docker compose up --build
```

访问：

- 前端：<http://127.0.0.1:3000>
- 后端：<http://127.0.0.1:8000>
- API 文档：<http://127.0.0.1:8000/docs>

Compose 自动读取同目录 `.env` 并将智谱配置注入后端。`backend/data` 挂载到宿主机；Hugging Face 命名卷仅在切换回本地 sentence-transformers 时使用。

停止：

```bash
docker compose down
```

## 测试

```powershell
cd backend
pytest
```

测试覆盖：

- 文本切片 metadata、`chunk_id`、`stable_id`
- RAG Prompt 的规则、问题和引用
- 智谱 Embedding-3 请求参数、批量结果顺序和向量归一化
- 智谱 GLM-5.1 请求地址、模型名和思考模式
- 计算器安全求值与时间工具
- `GET /health`
- `GET /api/tools`
- `POST /api/tools/test`

前端生产构建检查：

```powershell
cd frontend
npm run build
```

## API 摘要

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |
| POST | `/api/documents/upload` | 上传并索引单个文档 |
| GET | `/api/documents` | 文档列表 |
| DELETE | `/api/documents/{id}` | 删除文档与向量 |
| POST | `/api/chat/rag` | 普通 RAG 问答 |
| POST | `/api/chat/agent` | Agent 问答 |
| GET | `/api/history/sessions` | 会话列表 |
| GET | `/api/history/sessions/{id}` | 会话消息 |
| DELETE | `/api/history/sessions/{id}` | 删除会话 |
| GET | `/api/tools` | 工具列表 |
| POST | `/api/tools/test` | 测试工具 |
| POST | `/api/memories/text` | 普通文字记忆入库 |
| POST | `/api/memories/secret` | 敏感记忆加密入库 |
| POST | `/api/memories/image` | 图片备注入库 |
| GET | `/api/memories/search?q=...` | 统一搜索文件和记忆 |
| GET | `/api/memories/secret/{id}/reveal` | 确认后解密敏感内容 |
| GET | `/api/memories` | 获取文字、图片和敏感记忆列表 |
| PUT | `/api/memories/{id}` | 编辑知识条目并更新向量 |
| DELETE | `/api/memories/{id}` | 删除知识条目、向量和图片文件 |
| PUT | `/api/documents/{id}` | 修改上传文档显示名称 |

## 常见问题

### 提示缺少 ZHIPU_API_KEY

确认项目根目录存在 `.env`，并设置 `ZHIPU_API_KEY=你的智谱API密钥`。修改后必须重启后端。

### 智谱 API 请求失败

检查 API Key、账户额度和网络访问。通用 RAG 应使用 `https://open.bigmodel.cn/api/paas/v4`；Coding 套餐专属端点不适用于普通通用 API 场景。

### `ModuleNotFoundError`

确认已激活 `backend/.venv`，并在该环境执行 `pip install -r requirements.txt`。不要从项目根目录直接执行 `uvicorn app.main:app`。

### PowerShell 无法激活虚拟环境

执行 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`，或直接使用 `.venv\Scripts\python` 调用模块。

### 前端提示 Network Error

确认后端 8000 端口已启动；检查 `.env` 的 `FRONTEND_ORIGINS` 和前端 `VITE_API_BASE_URL`。修改 Vite 环境变量后必须重启前端。

### 上传 PDF 后没有文本

扫描版 PDF 没有文本层，`pypdf` 无法直接提取，需要后续接入 OCR（PaddleOCR、Tesseract 或云 OCR）。

### Chroma 提示向量维度不一致

典型错误：

```text
Collection expecting embedding with dimension of 384, got 2048
```

这表示 Chroma 集合曾经写入 384 维的 Mock/BGE 向量，后来切换到了 2048 维的智谱 Embedding-3。Chroma 即使已经删除全部切片，仍会保留首次写入的向量维度。

项目会在集合确认为空时自动删除并重建集合，然后重试本次上传。如果集合仍有旧数据，为避免误删企业知识，项目不会自动重建，而会提示先备份并重新建立全部文档索引。

切换 Embedding 模型或 `EMBEDDING_DIMENSIONS` 后，原向量不能继续使用。应使用新模型重新索引全部文档。

### 切换模型后 FAISS 报维度变化

停止后端，清空 `backend/data/faiss`（保留目录即可），重启并重新上传文档。

### Windows 文件被占用

停止正在运行的 Uvicorn/测试进程后再清理 `data`。生产部署不要让多个进程同时写同一个本地 FAISS 索引。

## Linux 部署注意事项

- 推荐使用 Docker Compose 并将 `backend/data` 备份到持久化磁盘。
- 本地 sentence-transformers 推理主要使用 CPU；大规模文档建议配置 GPU 镜像或改用 Embedding API。
- 反向代理应为上传接口设置合理的请求体限制和超时。
- 正式公网部署要配置 HTTPS、身份认证、租户隔离、上传大小限制和恶意文件扫描。
- SQLite 适合单机 MVP；多实例部署应迁移到 PostgreSQL。
- FAISS 本地文件不适合多个后端副本并发写入；多实例优先使用 Milvus 等服务型向量库。

## 后续扩展

1. OCR、Excel、PPT、网页和对象存储文档源。
2. PostgreSQL、用户体系、RBAC、部门/租户知识库隔离。
3. Milvus/Qdrant/Elasticsearch 完整实现与混合检索。
4. BM25 + Vector Hybrid Search、Reranker 和查询改写。
5. 流式输出、会话上下文、多轮问题重写和反馈评价。
6. 基于 LangGraph 的可配置 Agent、更多业务工具和人工审批节点。
7. 文档去重、增量更新、索引任务队列和进度查询。
8. 可观测性、Prompt/模型版本管理、离线评测与 RAGAS 指标。
9. API 鉴权、限流、审计日志、PII 脱敏和内容安全。
