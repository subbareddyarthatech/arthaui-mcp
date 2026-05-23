import re

import httpx


def http_error(e: Exception) -> dict:
    if isinstance(e, httpx.HTTPStatusError):
        return {
            "error": True,
            "status": e.response.status_code,
            "message": e.response.text[:500] or str(e),
        }
    return {"error": True, "message": f"{type(e).__name__}: {e}"}


def norm(s: str | None) -> str:
    """Uppercase + strip non-alphanumerics.

    'ERC-20', 'erc20', 'ERC 20' all collapse to 'ERC20'.
    """
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())
