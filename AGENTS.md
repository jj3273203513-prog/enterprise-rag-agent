# 项目协作与 Codex 开发规范

## 开发前必读

开始任何任务前，按顺序阅读：

1. `docs/PROJECT_STATUS.md`：当前实现状态、设计决策、已知问题。
2. `TODO.md`：后续任务优先级，避免重复开发或越级扩展。
3. `README.md`：完整目录结构、环境变量、启动和使用说明。
4. 本文件：项目级开发约束。

如果文档与代码不一致，以实际代码和测试结果为准，并在本次修改中同步修正文档。

## 项目启动

### 后端

```powershell
cd backend
.venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

首次运行且没有虚拟环境时：

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
```

### 前端

```powershell
cd frontend
npm install
npm run dev
```

访问地址：

- 前端：`http://127.0.0.1:5173`
- 后端：`http://127.0.0.1:8000`
- Swagger：`http://127.0.0.1:8000/docs`

不要覆盖已经存在的 `.env`。需要新建时从 `.env.example` 复制，并由用户自行配置真实密钥。

## 修改后必须运行的检查

修改 Python 后端代码后：

```powershell
cd backend
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m compileall -q app tests
```

修改 React、TypeScript、CSS、前端配置或 API 类型后：

```powershell
cd frontend
npm run build
```

修改 Docker Compose 后，若当前机器安装了 Docker：

```powershell
docker compose config
```

提交前至少运行：

```powershell
git diff --check
git status -sb
```

如果某项检查因环境缺失无法执行，必须在最终说明中明确写出未验证内容和原因。

## 不要随意修改或删除

- 不要读取、展示、提交或覆盖 `.env` 中的真实密钥。
- 不要提交 `.env`、`backend/.venv/`、`frontend/node_modules/`、`frontend/dist/`。
- 不要删除或清空 `backend/data/`，其中可能包含用户文档、Chroma/FAISS 索引和 SQLite 历史。
- 不要为了修复向量维度问题自动删除非空 Chroma 集合。
- 不要修改 `frontend/package-lock.json`，除非本次任务确实改变 npm 依赖。
- 不要修改 `backend/requirements.txt`，除非新增、删除或调整 Python 依赖确有必要。
- 不要改变 API 路径、请求/响应字段、数据库表结构或默认模型配置，除非任务明确要求；发生此类变化时必须同步更新测试、README 和交接文档。
- 不要把 Milvus 描述为已完成；当前只有预留接口。
- 不要将当前规则型 Agent 描述为 GLM Function Calling 或 LangGraph Agent。
- 未经用户明确要求，不要执行重建全部索引、删除历史数据、推送 GitHub 或创建发布版本。

## 代码注释规范

本项目的代码注释和说明文档统一使用中文。

修改现有代码或新增代码时，必须遵守以下要求：

1. 每个 Python 模块都应包含简洁的中文模块 docstring，说明该文件的主要职责。
2. 每个类、函数和方法都应包含中文 docstring，说明用途、关键输入输出或重要约束。
3. 对核心业务流程、复杂判断、兼容逻辑、异常处理、外部 API 调用和不直观的实现，应添加必要的中文行内注释，重点解释设计原因和关键行为。
4. 不要求逐行添加注释；不要为显而易见的赋值、简单返回或能够从命名直接理解的代码添加重复、无信息量的注释。
5. 修改代码时同步检查附近注释是否仍与实际行为一致；过期或误导性的注释必须一并更新。
6. 测试代码也遵循上述规范。测试函数的中文 docstring 应明确说明该测试验证的行为。

## 代码风格和目录规范

- 后端路由只负责参数接收、依赖注入、HTTP 异常转换和响应组装；业务逻辑放在 service 或专用模块中。
- 数据库 ORM 放在 `backend/app/models.py`，Pydantic API 模型放在 `backend/app/schemas.py`。
- 文档解析、切片、Embedding、LLM、向量库各自保持独立模块，不要把流程重新堆到路由文件。
- 新增向量库必须实现 `VectorStoreService` 统一接口。
- 新增 Embedding 或 LLM provider 应通过现有工厂注册，并保持 Mock 模式可测试。
- 新增 Agent 工具应继承 `BaseTool`，提供名称、描述、参数 Schema、`run()` 方法和测试。
- 前端 API 类型统一放在 `frontend/src/api/client.ts`。
- 页面级状态和请求放在 `frontend/src/pages/`，可复用展示和输入逻辑放在 `frontend/src/components/`。
- 样式继续维护在 `frontend/src/styles/main.css`，除非明确决定引入新的样式体系。
- 优先复用现有模式，不做与任务无关的大规模重构。
- 所有路径配置必须通过环境变量或现有 `Settings`，不要写死用户机器绝对路径。

## 测试规范

- 修复 Bug 必须增加能够复现该 Bug 的回归测试。
- 新增后端接口至少覆盖成功路径、关键校验和主要失败路径。
- 外部智谱 API 测试默认使用 Mock HTTP 响应，不消耗用户额度。
- 涉及向量库的测试使用 `tmp_path`，不得写入真实 `backend/data/`。
- 涉及上传的测试不得覆盖或删除用户已有文档。
- 保持测试可离线运行，不依赖真实 API Key。

## 文档同步规则

- 功能状态变化时更新 `docs/PROJECT_STATUS.md`。
- 新增、完成或调整后续任务时更新 `TODO.md`。
- 新增文件、命令、环境变量或接口时更新 `README.md`。
- 修改开发约束时更新本文件。

## 当前关键实现边界

- 普通 RAG 是严格知识库模式，无检索结果时不会调用 LLM。
- Agent 使用正则和关键词选择工具，不是模型自主 Function Calling。
- 会话历史已持久化，但尚未参与 LLM 多轮上下文。
- 文档索引是同步流程，没有后台任务和真实索引进度。
- 默认向量库为 Chroma；FAISS 可用；Milvus 未实现。
- 当前存储适合单机 MVP，不适合多实例并发写入。
