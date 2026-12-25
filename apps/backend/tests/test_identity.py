import secrets
import time
from uuid import uuid4

import jwt
import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from researchrag.core.config import Settings
from researchrag.main import create_app
from researchrag.modules.identity.router import verify


def claims() -> dict[str, object]:
    return {
        "sub": str(uuid4()),
        "session_id": str(uuid4()),
        "role": "authenticated",
        "aud": "authenticated",
        "iss": "https://identity.example",
        "iat": int(time.time()),
        "exp": int(time.time()) + 300,
    }


@pytest.mark.parametrize(
    "change",
    [
        {"exp": 1},
        {"iss": "wrong"},
        {"aud": "wrong"},
        {"role": "anon"},
        {"is_anonymous": True},
        {"session_id": None},
        {"sub": "bad"},
        {"iat": int(time.time()) + 500},
        {"nbf": int(time.time()) + 500},
    ],
)
def test_invalid_claims(change: dict[str, object]) -> None:
    secret = secrets.token_hex(32)
    settings = Settings(
        environment="test",
        jwt_secret=SecretStr(secret),
        jwt_issuer="https://identity.example",
    )
    with pytest.raises(HTTPException) as error:
        verify(jwt.encode(claims() | change, secret, algorithm="HS256"), settings)
    assert error.value.status_code == 401


def test_signature_and_required_fields() -> None:
    secret = secrets.token_hex(32)
    settings = Settings(
        environment="test",
        jwt_secret=SecretStr(secret),
        jwt_issuer="https://identity.example",
    )
    data = claims()
    assert (
        str(verify(jwt.encode(data, secret, algorithm="HS256"), settings)[0])
        == data["sub"]
    )
    tokens = [
        jwt.encode(data, secrets.token_hex(32), algorithm="HS256"),
        jwt.encode(data, secret, algorithm="HS512"),
        "malformed",
    ]
    for field in data:
        tokens.append(
            jwt.encode(
                {k: v for k, v in data.items() if k != field}, secret, algorithm="HS256"
            )
        )
    for token in tokens:
        with pytest.raises(HTTPException) as error:
            verify(token, settings)
        assert error.value.status_code == 401


@pytest.mark.anyio
async def test_bearer_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RESEARCHRAG_ENVIRONMENT", "test")
    monkeypatch.setenv("RESEARCHRAG_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("RESEARCHRAG_JWT_ISSUER", "https://identity.example")
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://test"
    ) as client:
        for headers in ({}, {"Authorization": "Bearer invalid"}):
            response = await client.get("/api/v1/me", headers=headers)
            assert (
                response.status_code == 401
                and response.headers["www-authenticate"] == "Bearer"
            )


def test_production_key_configuration() -> None:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    settings = Settings(
        environment="production",
        jwt_issuer="https://identity.example",
        jwt_algorithm="ES256",
        jwt_public_key=public.decode(),
    )
    data = claims()
    signed = jwt.encode(data, key, algorithm="ES256")
    assert str(verify(signed, settings)[0]) == data["sub"]
    with pytest.raises(HTTPException) as error:
        verify(signed, settings.model_copy(update={"jwt_algorithm": "HS256"}))
    assert error.value.status_code == 503
