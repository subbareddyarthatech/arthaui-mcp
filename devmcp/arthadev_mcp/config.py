from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Local clone of the repo this MCP introspects + modifies.
    # Empty -> falls back to process CWD. In hosted mode the entrypoint clones the
    # repo here on container start.
    local_repo_path: str = ""

    # Hosted mode flips two behaviours:
    #   1. HTTP transport is the entry point (vs stdio for local).
    #   2. Filesystem writes are refused — tools return artifacts only.
    hosted_mode: bool = False

    # Auth0 — only used when hosted_mode is true.
    auth0_domain: str = ""
    auth0_audience: str = ""

    # HTTP transport.
    http_host: str = "127.0.0.1"
    http_port: int = 8000

    # Publicly reachable URL (Railway / Cloud Run injects host; we set this in env).
    # Published in /.well-known/oauth-protected-resource so MCP clients can discover auth.
    public_url: str = ""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()
