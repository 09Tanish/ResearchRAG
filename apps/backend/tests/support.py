import os
import secrets
import time
from collections.abc import AsyncIterator
from uuid import uuid4

import jwt
import psycopg
import pytest
from httpx import ASGITransport, AsyncClient

from researchrag.main import create_app

pytestmark = [
    pytest.mark.anyio,
    pytest.mark.skipif("RR_TEST_APP" not in os.environ, reason="make test-db"),
]
base = "/api/v1/workspaces"
type Account = tuple[str, dict[str, str]]
type Suite = tuple[AsyncClient, list[Account]]


@pytest.fixture
async def suite(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[Suite]:
    monkeypatch.delenv("RR_OPENAI_KEY", raising=False)
    key = secrets.token_hex(32)
    issuer = "https://identity.example"
    monkeypatch.setenv("RESEARCHRAG_ENVIRONMENT", "test")
    monkeypatch.setenv("RESEARCHRAG_JWT_ISSUER", issuer)
    monkeypatch.setenv("RESEARCHRAG_JWT_SECRET", key)
    monkeypatch.setenv(
        "RESEARCHRAG_DATABASE_URL",
        os.environ["RR_TEST_APP"].replace("postgresql:", "postgresql+asyncpg:"),
    )
    app = create_app()
    accounts = []
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        with psycopg.connect(os.environ["RR_TEST_ADMIN"], autocommit=True) as db:
            for _ in range(4):
                subject, sid = uuid4(), uuid4()
                db.execute(
                    "INSERT INTO auth.sessions(id,user_id) VALUES(%s,%s)",
                    (sid, subject),
                )
                token = jwt.encode(
                    {
                        "sub": str(subject),
                        "session_id": str(sid),
                        "iat": int(time.time()),
                        "exp": int(time.time()) + 300,
                        "aud": "authenticated",
                        "role": "authenticated",
                        "iss": issuer,
                    },
                    key,
                    algorithm="HS256",
                )
                headers = {"Authorization": "Bearer " + token}
                profile = await client.get("/api/v1/me", headers=headers)
                accounts.append((profile.json()["id"], headers))
        yield client, accounts


async def create(client: AsyncClient, account: Account) -> str:
    res = await client.post(base, json={"name": " Example "}, headers=account[1])
    assert res.status_code == 201
    assert res.json()["role"] == "owner" and res.json()["name"] == "Example"
    return base + "/" + str(res.json()["id"])
