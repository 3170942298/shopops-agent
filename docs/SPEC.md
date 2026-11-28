\# ShopOps-Agent 项目全貌设计书 (SPEC)



\## 1. 项目定位

面向电商售后与运营场景的 AI Agent 后端服务，融合「复杂非结构化文档 RAG」与「动态结构化业务库 MCP 工具调用」，并配备高风险写操作护栏与自动化评测体系。



\## 2. 技术栈硬性约束（不随意引入重型框架）

\- 语言与环境：Python 3.11+（`uv` 或 `venv`）

\- Web 后端与测试：`FastAPI` + `Pydantic v2` + `SQLite` + `pytest` + `httpx`

\- 大模型调用：通过 `openai` 官方兼容 SDK 接入 DeepSeek / Qwen（API Key 仅存于 `.env`）

\- RAG 栈：`pdfplumber` / `PyMuPDF`（解析含表格 PDF）+ `rank\_bm25` + `ChromaDB` + 在线 Embedding/Rerank API

\- Agent 与工具：纯 Python 手写 ReAct/Tool-Calling 核心循环 + 官方 `modelcontextprotocol/python-sdk` 封装 MCP Server

\- 前端与部署：极简 `Streamlit` 或单页 HTML（`\[AUTO]` 生成）+ `Docker`



\## 3. 数据资产

\- 非结构化文档（`data/docs/`）：20–30 份真实公开家电/3C 商品说明书 PDF（含参数表格）+ 平台退换货/价保规则文档。

\- 结构化数据库（`data/shopops.db`）：4 张 SQLite 表

&#x20; - `products(id, sku, name, category, price, warranty\_days)`

&#x20; - `orders(order\_id, user\_id, sku, paid\_amount, created\_at, status, shipping\_address)`

&#x20; - `inventory(sku, stock\_qty, warehouse)`

&#x20; - `after\_sales\_tickets(ticket\_id, order\_id, ticket\_type, reason, status, created\_at)`



\## 4. 四阶段严格范围边界（严禁跨阶段超前开发）

\- \*\*V1（第1周 · 后端与检索基线）\*\*：

&#x20; - 数据库建表 + 1000 条含边界条件的模拟数据；

&#x20; - 真实 PDF 文本与表格解析入库；

&#x20; - FastAPI 基础查询接口（查订单、按 BM25 关键词搜文档）+ 至少 6 条 pytest 正常/异常/边界测试。

\- \*\*V2（第2周 · 生产级混合 RAG）\*\*：

&#x20; - 保留标题/表格结构的文档切分 + ChromaDB 向量化；

&#x20; - 混合检索（BM25 + 向量 RRF 融合）+ Rerank 重排；

&#x20; - 接入 LLM（SSE 流式输出）+ 程序硬绑定原文出处与页码 + 无依据拒答 + API 超时优雅降级。

\- \*\*V3（第3周 · Agent + MCP + 护栏 + 部署）\*\*：

&#x20; - 用官方 MCP Python SDK 封装只读查询工具（查订单/查库存）与写工具（创建售后工单/申请改地址）；

&#x20; - 手写原生 Agent 循环（支持多步调 MCP + 查 RAG 联动，设 `max\_steps` 防死循环）；

&#x20; - 写操作风控护栏（只读自动执行，涉及退款/改地址强制挂起返回待人工确认预览）；

&#x20; - 极简网页演示界面 + Docker 公网部署。

\- \*\*V4（第4周 · 自动化评测与优化报告）\*\*：

&#x20; - 构造 40 题固定评测集 `data/eval\_dataset.json`（事实参数、规则日期边界、多步查库、拒答/注入）；

&#x20; - 编写 `eval/run\_eval.py` 对比 V1/V2/V3 的 Recall@3、准确率、拒答率、平均延迟；

&#x20; - 沉淀 3 个真实 Bad Case 修复案例写入 `README.md`。

