from fastapi import FastAPI,HTTPException, Query
from pydantic import BaseModel
from typing import Literal
from app import db
from app.rag import retriever


app = FastAPI()

class HealthResponse(BaseModel):
    status: Literal["ok"]

class OrderResponse(BaseModel):
    order_id: str
    sku: str
    created_at: str
    status: str
    shipping_address: str
    user_id: int
    paid_amount: int  # 单位为分

class OrderDetailResponse(OrderResponse):
    product_name: str
    unit_price: int  # 单位为分
    warranty_days: int

class DocumentHit(BaseModel):
    doc_name: str
    page: int
    score: float
    snippet: str



@app.get("/health", response_model=HealthResponse, status_code=200)
def health() -> HealthResponse:
    return HealthResponse(status="ok")

@app.get("/orders/{order_id}", response_model=OrderDetailResponse)
def order_detail(order_id: str) -> OrderDetailResponse:
    order_detail = db.get_order_detail(order_id)
    if order_detail is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return OrderDetailResponse(**order_detail)

@app.get("/users/{user_id}/orders", response_model=list[OrderResponse])
def user_orders(user_id: int, status: str | None = None, limit: int = Query(20, ge=1, le=100)) -> list[OrderResponse]:
    orders = db.list_user_orders(user_id, status, limit)
    return [OrderResponse(**order) for order in orders]

@app.get("/docs/search", response_model=list[DocumentHit])
def docs_search(q: str = Query(...), top_k: int = Query(3, ge=1, le=10)) -> list[DocumentHit]:
    q = q.strip()
    if not q:
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    results = retriever.search_documents(q, top_k)
    return [DocumentHit(**result) for result in results]