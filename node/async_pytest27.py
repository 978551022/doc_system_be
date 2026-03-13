import pytest
from httpx import ASGITransport, AsyncClient

from main import app


# 指定使用asyncio作为anyio的后端，避免依赖trio
@pytest.mark.anyio()
async def test_root():
    async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://127.0.0.1:8002"
    ) as ac:
        response = await ac.get("/args/", params={"name": "wushibo", "age": 18})
    assert response.status_code == 200
    assert response.json() == {"message": "Hello " + "wushibo" + " " + "18"}
