"""Cloud entry point. Keep configuration failures free of user-supplied values."""

import os
from urllib.parse import urlsplit

import uvicorn
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from sqlalchemy.engine import make_url

from researchrag.core.config import Settings


def validate(settings: Settings) -> None:
    url = urlsplit(settings.auth_url or "")
    db = make_url(
        settings.database_url.get_secret_value() if settings.database_url else ""
    )
    if (
        settings.environment != "production"
        or settings.jwt_secret is not None
        or not settings.auth_api_key
        or not settings.auth_api_key.get_secret_value().startswith("sb_publishable_")
        or url.scheme != "https"
        or not url.hostname
        or settings.auth_url != f"https://{url.hostname}/auth/v1"
        or settings.jwt_issuer != settings.auth_url
        or db.drivername != "postgresql+asyncpg"
        or not db.host
        or not db.password
        or (db.username or "").split(".")[0] != "researchrag"
        or db.query != {"ssl": "verify-full"}
    ):
        raise ValueError("Invalid production settings")
    key = load_pem_public_key((settings.jwt_public_key or "").encode())
    if (
        settings.jwt_algorithm == "ES256"
        and isinstance(key, ec.EllipticCurvePublicKey)
        and isinstance(key.curve, ec.SECP256R1)
    ):
        return
    if (
        settings.jwt_algorithm == "RS256"
        and isinstance(key, rsa.RSAPublicKey)
        and key.key_size >= 2048
    ):
        return
    raise ValueError("Incompatible signing key")


if __name__ == "__main__":
    try:
        validate(Settings())
        port = int(os.environ["PORT"])
    except Exception:  # noqa: BLE001 - avoid logging provider credentials
        raise SystemExit("Invalid production configuration") from None
    uvicorn.run(
        "researchrag.main:app",
        host="0.0.0.0",
        port=port,
        access_log=False,
        proxy_headers=False,
    )
