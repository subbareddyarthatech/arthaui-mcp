import logging
from typing import Any, Literal

import httpx

from ..auth import current as auth_current
from ..config import settings

log = logging.getLogger("neobank")

Service = Literal["core", "exchange", "banks", "cards", "payments"]

_SERVICE_BASES: dict[Service, str] = {
    "core": settings.neobank_core_url,
    "exchange": settings.neobank_exchange_url,
    "banks": settings.neobank_banks_url,
    "cards": settings.neobank_cards_url,
    "payments": settings.neobank_payments_url,
}


def _fast_hash(s: str) -> str:
    """FNV-1a 64-bit dual hash matching User/src/api/deviceFingerprint.js fastHash."""
    h1 = 0x811C9DC5
    h2 = 0x01000193
    mask32 = 0xFFFFFFFF
    for ch in s:
        c = ord(ch)
        h1 = ((h1 ^ c) * 0x01000193) & mask32
        h2 = ((h2 ^ c) * 0x811C9DC5) & mask32
    return f"{h1:08x}{h2:08x}"


def build_idempotency_key(user_id: str, params: list[str], payload: dict | None) -> str:
    parts = [user_id]
    payload = payload or {}
    for key in params:
        parts.append(str(payload.get(key, "")))
    return _fast_hash(":".join(parts))


class NeoBankClient:
    """Forwards the user's Auth0 JWT to a specific Neo Bank microservice."""

    def __init__(self, user_token: str, user_sub: str):
        self._token = user_token
        self._user_sub = user_sub

    def _base(self, service: Service) -> str:
        base = _SERVICE_BASES.get(service, "")
        if not base:
            raise RuntimeError(f"Neo Bank service '{service}' base URL not configured")
        return f"{base.rstrip('/')}/{settings.neobank_api_version}"

    def _headers(self, extra: dict | None = None) -> dict:
        h = {"Authorization": f"Bearer {self._token}"}
        if extra:
            h.update(extra)
        return h

    async def get(self, service: Service, path: str, **params) -> Any:
        url = f"{self._base(service)}/{path.lstrip('/')}"
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, params=params or None, headers=self._headers())
            log.warning("Neo Bank GET %s -> %s body=%s", url, r.status_code, r.text[:500])
            r.raise_for_status()
            return r.json()

    @classmethod
    async def current(cls) -> "NeoBankClient":
        """Resolve the user's token via the auth subsystem and return a client."""
        token, sub = await auth_current.get_token_and_sub()
        return cls(user_token=token, user_sub=sub)

    async def post(
        self,
        service: Service,
        path: str,
        json: dict | None = None,
        *,
        idempotency_params: list[str] | None = None,
    ) -> Any:
        body = dict(json or {})
        headers: dict[str, str] = {}
        if idempotency_params is not None:
            headers["X-Idempotency-Key"] = build_idempotency_key(self._user_sub, idempotency_params, body)
            # Mirror the UI: append a synthetic deviceId so backend audit captures the chat session.
            body.setdefault("deviceId", _fast_hash(f"chat-agent:{self._user_sub}"))

        url = f"{self._base(service)}/{path.lstrip('/')}"
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(url, json=body, headers=self._headers(headers))
            if r.status_code >= 400:
                log.error(
                    "Neo Bank POST %s -> %s body=%s", url, r.status_code, r.text[:1000]
                )
            r.raise_for_status()
            return r.json()
