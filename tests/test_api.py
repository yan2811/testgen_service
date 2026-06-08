import os
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


@pytest.mark.asyncio
async def test_health_check_v1(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_generate_with_natural_language(client):
    deepseek_key = os.environ.get("DEEPSEEK_API_KEY", "")
    response = await client.post("/api/v1/generate", json={
        "llm_api_key": deepseek_key or "sk-test",
        "llm_provider": "deepseek",
        "input_content": "Public API at https://httpbin.org — GET /json returns a JSON object with slideshow info.",
        "input_format": "natural",
        "test_style": "httpx_sync",
        "include_categories": ["happy_path"],
    })
    assert response.status_code == 200
    data = response.json()
    if data["success"]:
        assert len(data["test_files"]) > 0
        assert data["validation"] is not None
    else:
        assert "error" in data


@pytest.mark.asyncio
async def test_generate_rejects_missing_api_key(client):
    response = await client.post("/api/v1/generate", json={
        "input_content": "Some API description here",
        "input_format": "natural",
    })
    assert response.status_code == 422  # llm_api_key is required


@pytest.mark.asyncio
async def test_generate_rejects_empty_input(client):
    response = await client.post("/api/v1/generate", json={
        "llm_api_key": "sk-test",
        "input_content": "short",
        "input_format": "natural",
    })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_generate_rejects_invalid_format(client):
    response = await client.post("/api/v1/generate", json={
        "llm_api_key": "sk-test",
        "input_content": "Some API description here",
        "input_format": "invalid_format",
    })
    assert response.status_code == 422
