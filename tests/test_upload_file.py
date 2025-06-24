import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.mark.asyncio
async def test_upload_file():
    client = TestClient(app)
    with open("test.pdf", "rb") as f:
        response = client.post("/api/v1/upload", files={"files": ("test.pdf", f, "application/pdf")})
    assert response.status_code == 200
    assert "files" in response.json()
