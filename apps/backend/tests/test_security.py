import logging
import re
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from researchrag.main import create_app


@pytest.mark.anyio
async def test_contract_requires_bearer() -> None:
    app = create_app()
    paths = app.openapi()["paths"]
    assert "/api/v1/workspaces/{wid}/documents/{did}/permissions" in paths
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        for path, methods in paths.items():
            if path.startswith("/health/"):
                continue
            for method, operation in methods.items():
                assert operation["security"] == [{"HTTPBearer": []}]
                response = await client.request(
                    method, re.sub(r"{\w+}", str(uuid4()), path), json={}
                )
                assert response.status_code == 401, (method, path)
                assert "no-store" in response.headers["cache-control"]


@pytest.mark.anyio
async def test_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RESEARCHRAG_REQUESTS_PER_MINUTE", "2")
    monkeypatch.setenv("RESEARCHRAG_MAX_REQUEST_BYTES", "4")
    monkeypatch.setattr(
        "researchrag.core.security.time", type("Clock", (), {"monotonic": lambda: 120})
    )

    async def chunks() -> AsyncIterator[bytes]:
        yield b"1234"
        yield b"5"

    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test"
    ) as client:
        for body in (b"12345", chunks()):
            assert (
                await client.post("/api/v1/workspaces", content=body)
            ).status_code == 413
        response = await client.get(
            "/api/v1/me", headers={"X-Forwarded-For": "192.0.2.1"}
        )
        assert response.status_code == 429 and response.headers["retry-after"] == "60"
        assert (await client.get("/health/live")).status_code == 200


@pytest.mark.anyio
async def test_cors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RESEARCHRAG_CORS_ORIGINS", '["*"]')
    with pytest.raises(ValidationError):
        create_app()
    monkeypatch.setenv("RESEARCHRAG_CORS_ORIGINS", '["https://ui.example"]')
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test"
    ) as client:
        for origin, status in (
            ("https://ui.example", 200),
            ("https://other.example", 400),
        ):
            res = await client.options(
                "/api/v1/me",
                headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
            )
            assert res.status_code == status
            assert res.headers.get("access-control-allow-origin") == (
                origin if status == 200 else None
            )
            assert "access-control-allow-credentials" not in res.headers


@pytest.mark.anyio
async def test_redaction(caplog: pytest.LogCaptureFixture) -> None:
    app = create_app()
    marker = "sensitive-marker"

    @app.get("/api/v1/check/{value}")
    async def check(value: str, number: int) -> None:
        raise ValueError(value)

    caplog.set_level(logging.INFO, logger="researchrag.requests")
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        for number, status in ((marker, 422), ("1", 500)):
            res = await client.get(
                "/api/v1/check/" + marker,
                params={"number": number},
                headers={"Authorization": "Bearer " + marker},
            )
            assert res.status_code == status
            assert res.headers["x-frame-options"] == "DENY"
            assert res.headers["x-request-id"] in caplog.text
            assert marker not in res.text
    assert marker not in caplog.text
