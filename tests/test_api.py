import pytest
from fastapi.testclient import TestClient
from app.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_order_detail_returns_order_and_product_fields(client):
    response = client.get("/orders/SO-PP-DAY6")
    assert response.status_code == 200
    data = response.json()
    assert data["order_id"] == "SO-PP-DAY6"
    assert data["user_id"] == 10001
    assert data["sku"] == "SKU-KETTLE"
    assert data["paid_amount"] == 19900
    assert data["product_name"] == "多功能养生壶"
    assert data["unit_price"] == 16900
    assert data["warranty_days"] == 365

def test_order_detail_returns_404_for_unknown_order(client):
    response = client.get("/orders/SO-NOT-EXIST")
    assert response.status_code == 404

def test_user_orders_filters_status_and_limits_results(client):
    response = client.get("/users/10001/orders", params={"status": "delivered", "limit": 1})
    assert response.status_code == 200
    orders = response.json()
    assert len(orders) == 1
    order = orders[0]
    assert order["user_id"] == 10001
    assert order["status"] == "delivered"

def test_docs_search_finds_real_kettle_manual(client):
    response = client.get("/docs/search", params={"q": "养生壶", "top_k": 3})
    assert response.status_code == 200
    results = response.json()
    assert len(results) > 0 and len(results) <= 3
    for hit in results:
        assert "doc_name" in hit and isinstance(hit["doc_name"], str)
        assert "page" in hit and isinstance(hit["page"], int) and hit["page"] > 0
        assert "score" in hit and isinstance(hit["score"], float)
        assert "snippet" in hit and isinstance(hit["snippet"], str)
    # Check that at least one result is from the kettle manual
    assert any("多功能养生壶使用说明书.pdf" in hit["doc_name"] for hit in results)

@pytest.mark.parametrize("q", ["", "   "])

def test_docs_search_rejects_blank_query(client, q):
    response = client.get("/docs/search", params={"q": q})
    assert response.status_code == 400
    assert response.json()["detail"] == "Query cannot be empty"

def test_docs_search_rejects_out_of_range_top_k(client):
    response = client.get("/docs/search", params={"q": "养生壶", "top_k": 99})
    assert response.status_code == 422

def test_docs_search_returns_empty_list_when_nothing_matches(client):
    response = client.get("/docs/search", params={"q": "火星飞船"})
    assert response.status_code == 200
    assert response.json() == []

