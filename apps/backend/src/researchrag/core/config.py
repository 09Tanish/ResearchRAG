from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RESEARCHRAG_")
    environment: Literal["development", "test", "production"] = "production"
    database_url: SecretStr | None = None
    auth_url: str | None = None
    auth_api_key: SecretStr | None = None
    jwt_secret: SecretStr | None = None
    jwt_issuer: str | None = None
    jwt_public_key: str | None = None
    jwt_algorithm: Literal["HS256", "ES256", "RS256"] = "HS256"
    max_request_bytes: int = Field(default=65536, gt=0)
    requests_per_minute: int = Field(default=600, gt=0)
    cors_origins: list[str] = Field(default_factory=list)

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, origins: list[str]) -> list[str]:
        for value in origins:
            url = urlsplit(value)
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or "*" in value
                or url.username is not None
                or value != f"{url.scheme}://{url.netloc}"
            ):
                raise ValueError("Provide exact HTTP(S) origins without paths")
        return origins
