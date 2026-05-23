from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Auth0 — used for JWT verification (issuer + JWKS) and OAuth metadata discovery.
    auth0_domain: str
    auth0_audience: str

    # Neo Bank microservices.
    neobank_core_url: str = "https://devcoreapi.artha.work"
    neobank_exchange_url: str = "https://devexchangeapi.artha.work"
    neobank_banks_url: str = "https://devbankapi.artha.work"
    neobank_cards_url: str = "https://devcardapi.artha.work"
    neobank_payments_url: str = "https://devpaymentsapi.artha.work"
    neobank_api_version: str = "api/v1"

    # HTTP transport — bind locally by default; entry point overrides via PORT/HOST env.
    http_host: str = "127.0.0.1"
    http_port: int = 8000

    # Public URL the server is reachable at — published in OAuth Protected Resource
    # Metadata. On Railway, set this to https://<your-service>.up.railway.app.
    public_url: str = ""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()
