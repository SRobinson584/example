"""Application configuration.

Adapted for the ``coding-workshop-participant`` repo: this app is deployed as a
single Lambda named ``api`` and reads the environment variables that
``infra/locals.tf`` injects into every function — note the names differ from the
reference app (``POSTGRES_PASS`` not ``POSTGRES_PASSWORD``, ``POSTGRES_NAME`` not
``POSTGRES_DB``), and ``IS_LOCAL`` drives the SSL requirement.

Defaults match the local LocalStack values so ``seed.py`` and ``uvicorn`` work
from the host without any extra configuration.
"""

import os

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration loaded from the injected environment (or a local .env)."""

    # Injected by infra/locals.tf (aliases are the exact env var names used there).
    postgres_user: str = Field(default="postgres", alias="POSTGRES_USER")
    postgres_password: str = Field(default="postgres123", alias="POSTGRES_PASS")
    postgres_db: str = Field(default="postgres", alias="POSTGRES_NAME")
    postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    # "true" locally (LocalStack), "false" in AWS — controls SSL below.
    is_local: bool = Field(default=True, alias="IS_LOCAL")

    cors_origins: str = Field(default="http://localhost:3000", alias="CORS_ORIGINS")

    # JWT auth. Override secret_key in production via the environment.
    secret_key: str = Field(default="dev-secret-change-me", alias="SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(
        default=60 * 8, alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )  # 8 hours

    # populate_by_name lets tests/code set fields by their Python name too.
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", populate_by_name=True
    )

    @property
    def database_url(self) -> str:
        # A DATABASE_URL env var (e.g. a SQLite URL used by the test suite) takes
        # precedence over the Postgres connection built from the settings above.
        override = os.getenv("DATABASE_URL")
        if override:
            return override
        url = (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )
        # AWS Aurora requires TLS; LocalStack/local Postgres does not.
        if not self.is_local:
            url += "?sslmode=require"
        return url

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
