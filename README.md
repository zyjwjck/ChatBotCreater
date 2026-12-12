# ChatBotCreater

傻瓜式聊天机器人创建平台 —— 用户无需编程，通过向导、勾选配置和试运行即可创建、维护并发布多场景 ChatBot。

## 技术栈

- **LangGraph 1.x** — 每 Bot 编译专属图，支持版本/AB 图缓存
- **LangChain / OpenAI 兼容 API** — LLM 调用
- **FAISS + BM25** — 混合检索，支持重排与 Agent-RAG
- **SQLite** — 元数据、版本、发布、工具、队列、日志
- **FastAPI** — REST API、公开聊天、嵌入页
- **Vue 3 + TypeScript + Vite + Pinia** — 主前端（`web/`），Dify 风格控制台
- **原生 JS + CSS** — 兼容 fallback（`src/service/static/`）

## 快速启动

```bash
venv\Scripts\activate
pip install -r requirements.txt

set LLM_API_KEY=sk-your-key
set LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
set LLM_MODEL=qwen-plus

python -m uvicorn src.service.app:app --host 0.0.0.0 --port 8000
```

首次运行或前端源码变更后，先构建 Vue 前端：

```bash
cd web
npm install
npm run build
cd ..
```

构建产物输出到 `src/service/static/vue/`，后端根路径会优先返回它。开发时也可单独启动 Vite 开发服务器（自动代理 `/api` 到 `http://localhost:8200`）：

```bash
cd web && npm run dev
```

打开 `http://localhost:8000`（或 Vite 的 `http://localhost:5173`）：

- 首次使用：注册账号，默认成为 workspace Owner
- 控制台：`/`（hash 路由：`#/dashboard`、`#/apps`、`#/apps/:id/config`、`#/apps/:id/publish`、`#/analytics` 等）
- 公开聊天：`/chat/{slug}`
- 嵌入页面：`/embed/{bot_id}`

如需升级旧数据库：

```bash
python -m src.storage.migrate
```

## 典型流程

1. 控制台点击“创建向导”，按 4 步完成 Bot 初配：
   1. 创建对话机器人（名称、用途）
   2. 设置意图模块（1-10 种，每种填写分类名称和描述，由大模型语义分类）
   3. 设置各意图分支的任务逻辑（RAG 知识库检索 或 直接大模型对话）
   4. 确认结果并完成创建
2. 在编辑器中调整意图、提示词、模型与 RAG 预设
3. 右侧试运行面板测试草稿配置
4. 保存草稿后到发布页发布
5. 发布页获取 Web URL、iframe 嵌入代码、API Key
6. 开启 AB Test 对照两个版本
7. 在统计页按时间、Bot、场景、状态、事件筛选，并回放请求

## 界面预览

应用编辑页（多意图策略与任务逻辑配置）

![应用编辑-多意图策略](./.screenshots/1%20应用编辑-多意图策略.png)

应用编辑页（全局策略、敏感词与高级配置）

![应用编辑-全局策略](./.screenshots/2%20应用编辑-全局策略.png)

知识库编辑页（文档导入、分块与召回调试）

![知识库编辑](./.screenshots/3%20知识库编辑.png)

工具与 MCP 管理页（注册 HTTP / 内置工具，接入 MCP Server）

![MCP与工具](./.screenshots/4%20MCP与工具.png)

## 意图识别模式

一个 ChatBot 可配置 N 个意图模板（场景）。对用户问题分类时，两种模式互斥：

| 模式 | 说明 | 执行行为 |
|---|---|---|
| `single`（单选互斥） | 只识别 N 种中的一种意图 | 只执行置信度最高的场景 |
| `multi`（多选多命中） | 可同时识别 N 种中的多种意图 | 执行所有达标场景并聚合回答 |

配置字段为 `intent_recognition_mode`（`single` / `multi`，默认 `single`）。多选时可用 `aggregation_mode` 选择 `primary_with_supplement`（主意图 + 补充）、`concatenate`（直接拼接）或 `summarize`（模型汇总）。旧配置里的 `allow_multi_intent` / `allow_multi_scene` / `allow_multi_task` 任一为 true 会自动按 `multi` 处理。

分类方式参考 Dify 的问题分类器：每个意图由**名称 + 描述**定义，大模型按描述做**语义分类**（至少配置一个意图）。可选的 `intent_instructions` 用于补充分类规则、处理边界与歧义。`keywords` 是可选的辅助提示，仅给模型一点线索，不决定分类；未配置大模型时才作为兜底的字面匹配。

## RAG 预设

| 预设 | chunk_size | overlap | top_k | bm25_top_k | threshold | rerank |
|------|-----------:|--------:|------:|-----------:|----------:|-------:|
| 深度 | 300 | 50 | 10 | 10 | 0.5 | 是 |
| 标准 | 500 | 50 | 5 | 5 | 0.6 | 否 |
| 快速 | 800 | 100 | 3 | 3 | 0.7 | 否 |

选择预设后可在知识库页查看文档分块、重建索引、召回调试。

## 目录结构

```
src/
├── config/       # 配置与路径
├── storage/      # 21 张表 ORM + FAISS 向量存储 + 迁移脚本
├── engine/       # WorkflowState、节点、图编译器、分类器、RAG 检索
├── rag/          # 文档导入、分块、三档预设、重索引
├── memory/       # 短期会话记忆、长期用户记忆
├── guard/        # 敏感词、失败处理、人工介入队列
├── service/      # FastAPI、认证/RBAC、版本、发布、AB、工具、统计
│   └── static/   # vue/ 构建产物 + 原生 JS 兼容 fallback
└── logging/      # 请求日志与事件，按日期落盘 log/
web/              # Vue 3 + TS 前端源码（Vite / Pinia / vue-router）
├── src/api/      # 类型化 API 客户端与 TypeScript 类型
├── src/components/ # 外壳、Modal、Toast、确认框
├── src/composables/ # Toast / 确认对话框状态
├── src/router/   # hash 路由与登录守卫
├── src/stores/   # Pinia 认证状态
├── src/styles/   # Dify 风格 CSS token 与全局样式
└── src/views/    # 登录、工作台、应用、编辑、发布、知识库、模型、统计、工作空间
tests/            # pytest 测试套件
log/              # 请求日志、图快照
data/             # SQLite、FAISS 索引、上传文件
```

## 主要 API

- 认证：`/api/auth/register`、`/api/auth/login`、`/api/workspace/invite`
- Bot：`/api/chatbots`、`/api/chatbots/{id}`、`/api/chatbots/{id}/scenes`
- 版本：`/api/chatbots/{id}/versions`、`/versions/compare`、`/rollback`
- 发布：`/api/publish/{id}`、`/api/unpublish/{id}`、`/api/publish/{id}/info`
- AB：`/api/chatbots/{id}/ab-tests`、`/api/ab-tests/{id}/start|stop`
- 对话：`/api/chat`、`/api/trial/{id}`、`/api/public/chat/{slug_or_id}`
- RAG：`/api/rag-presets`、`/api/rag-documents/{kb_id}`、`/api/rag/debug`
- 工具：`/api/tools`、`/api/scenes/{id}/tools`
- 人工队列：`/api/handoff/queue`、`/api/handoff/{id}/take|resolve`
- 统计：`/api/analytics/dashboard|trend|details|replay|export`
- 审计：`/api/audit-logs`

## 运行测试

```bash
venv\Scripts\python.exe -m pytest tests/ -q
```

当前测试覆盖：认证与租户隔离、RBAC、版本回滚、AB 分流、工具绑定、人工队列、RAG 文档、多命中聚合、统计回放、前端模块结构。

## 能力清单

- [x] 多 Chatbot、多场景、意图模板、5 步创建向导
- [x] 多意图/多场景/多任务勾选与聚合执行
- [x] 草稿/发布态隔离、版本快照、对比、回滚
- [x] 发布页：Web URL、iframe、API Key、体验面板
- [x] AB Test：双版本、流量比例、确定性分流
- [x] 普通工具注册、场景绑定、权限范围、失败策略
- [x] RAG 三档预设、文档中心、重建索引、召回调试、Agent-RAG
- [x] 敏感词、人工介入队列、工作时间、等待时间
- [x] 多企业用户、JWT、RBAC、成员邀请、操作审计
- [x] 多维度统计、趋势、明细回放、CSV 导出
- [x] Dify 风格控制台、Modal/Toast、hash 路由、模块化静态资源
- [x] 结构化日志、图快照、按日期归档
