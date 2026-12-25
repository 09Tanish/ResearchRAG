import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from researchrag.main import create_app


@pytest.mark.anyio
@pytest.mark.parametrize("environment", ["development", "production"])
async def test_health_and_schema(
    environment: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("RESEARCHRAG_ENVIRONMENT", environment)
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test"
    ) as client:
        response = await client.get("/health/live")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        schema = await client.get("/openapi.json")
        if environment == "production":
            assert schema.status_code == 404
        else:
            assert "/health/live" in schema.json()["paths"]


def test_invalid_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RESEARCHRAG_ENVIRONMENT", "invalid")
    with pytest.raises(ValidationError):
        create_app()


@pytest.mark.anyio
async def test_missing_dependencies(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RESEARCHRAG_DATABASE_URL", raising=False)
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test"
    ) as client:
        assert (await client.get("/health/ready")).status_code == 503
        assert (await client.get("/health/live")).status_code == 200
