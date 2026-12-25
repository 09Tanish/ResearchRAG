import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from researchrag.core.config import Settings
from researchrag.production import validate


def test_release_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    key = ec.generate_private_key(ec.SECP256R1()).public_key()
    auth = "https://project.supabase.co/auth/v1"
    for name, value in {
        "ENVIRONMENT": "production",
        "JWT_ALGORITHM": "ES256",
        "JWT_PUBLIC_KEY": key.public_bytes(
            Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
        ).decode(),
        "AUTH_URL": auth,
        "JWT_ISSUER": auth,
        "AUTH_API_KEY": "sb_publishable_fixture",
        "DATABASE_URL": "postgresql+asyncpg://researchrag:fixture@db.example/postgres?ssl=verify-full",
    }.items():
        monkeypatch.setenv("RESEARCHRAG_" + name, value)
    validate(Settings())
    for name, value in {
        "ENVIRONMENT": "development",
        "JWT_ALGORITHM": "RS256",
        "JWT_SECRET": "fixture",
        "AUTH_URL": "http://project.supabase.co/auth/v1",
        "AUTH_API_KEY": "sb_secret_fixture",
        "DATABASE_URL": "postgresql+asyncpg://postgres:fixture@db.example/postgres?ssl=verify-full",
    }.items():
        with monkeypatch.context() as patch:
            patch.setenv("RESEARCHRAG_" + name, value)
            with pytest.raises(ValueError):
                validate(Settings())
