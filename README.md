# ShopOps-Agent（电商售后与运营辅助智能体）

面向电商售后与运营场景的 AI Agent 后端服务（当前已完成 **V1：后端骨架 + 复杂 PDF 解析 + 中文 BM25 检索基线 + 自动化接口测试**）。

## V1 已完成核心能力
- **真实多文档解析（`app/rag/parser.py`）**：解析 16 份真实家电说明书 PDF 与平台售后/价保规则（共 166 页记录、24 张候选表格），清洗表格 `None` 单元格并输出结构化元数据。
- **模拟电商业务库与安全查询（`scripts/seed_db.py` & `app/db.py`）**：SQLite 4 张表 1,000 条含边界场景（价保第6/8天、未发货、0库存等）的订单与商品数据，全程使用 `?` 参数化查询防 SQL 注入。
- **中文 BM25 检索与内存缓存（`app/rag/retriever.py`）**：基于 `jieba` 分词与 `BM25Okapi`，加索引缓存后查询耗时从首次约 **13.74s** 降至同进程 **~1ms**。
- **FastAPI 接口与自动化测试（`app/main.py` & `tests/test_api.py`）**：提供 `/health`、`/orders/{order_id}`、`/users/{user_id}/orders`、`/docs/search` 4 个接口及 9 条正常/异常/边界 `pytest` 用例。

## 快速启动指南

### 1. 创建并激活虚拟环境（Windows PowerShell）
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install pdfplumber fastapi uvicorn pydantic pytest httpx rank-bm25 jieba