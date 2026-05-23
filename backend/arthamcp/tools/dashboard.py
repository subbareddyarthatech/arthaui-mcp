"""Dashboard tools — announcements, account summary KPIs, cards, recent activity."""

import httpx

from ..neobank.client import NeoBankClient
from ._common import http_error


async def get_announcements() -> dict:
    client = await NeoBankClient.current()
    try:
        data = await client.get("core", "notices")
    except httpx.HTTPError as e:
        return http_error(e)
    items = []
    for n in data or []:
        items.append(
            {
                "id": n.get("id"),
                # API has a typo "tittle"; surface both for safety.
                "title": n.get("tittle") or n.get("title"),
                "content_html": n.get("content"),
            }
        )
    return {"announcements": items}


async def get_account_summary() -> dict:
    """High-level KPIs (Crypto Balance, Fiat Balance, counts)."""
    client = await NeoBankClient.current()
    try:
        data = await client.get("core", "vaults/kpi")
    except httpx.HTTPError as e:
        return http_error(e)
    rows = []
    for k in data or []:
        rows.append(
            {
                "name": k.get("name"),
                "value": k.get("value"),
                "is_count": bool(k.get("isCount")),
                "base_currency": k.get("baseCurrency"),
            }
        )
    return {"kpis": rows}


async def list_cards(page_size: int = 50) -> dict:
    """User's payment cards (virtual + physical)."""
    client = await NeoBankClient.current()
    try:
        cards = await client.get("cards", "cards", pageSize=page_size, pageNo=1)
    except httpx.HTTPError as e:
        return http_error(e)
    rows = []
    for c in cards or []:
        rows.append(
            {
                "id": c.get("id"),
                "type": c.get("type"),
                "image": c.get("image"),
                "number": c.get("number"),
                "name": c.get("cardName"),
                "holder_name": c.get("holderName"),
                "status": c.get("status"),
                "amount": c.get("amount"),
                "currency": c.get("currency"),
                "assoc": c.get("assoc"),
            }
        )
    return {"count": len(rows), "cards": rows}


async def list_recent_activity(page_size: int = 6) -> dict:
    """Cross-type recent activity (crypto deposit/withdraw, buy/sell, fiat).

    Use this for general 'recent activity' queries.
    """
    client = await NeoBankClient.current()
    try:
        items = await client.get(
            "core", "transactions/recent", pageSize=page_size, pageNo=1
        )
    except httpx.HTTPError as e:
        return http_error(e)
    rows = []
    for t in items or []:
        rows.append(
            {
                "id": t.get("id"),
                "action": t.get("action"),
                "action_type": t.get("actionType"),
                "tx_sub_type": t.get("txSubType"),
                "amount": t.get("amount"),
                "currency": t.get("currecncyCode"),  # API typo
                "network": t.get("network"),
                "address": t.get("address"),
                "date": t.get("date"),
                "status": t.get("status"),
                "counterparty": t.get("favouriteName"),
            }
        )
    return {"count": len(rows), "transactions": rows}


async def list_recent_transactions(kind: str = "deposit", page_size: int = 10) -> dict:
    """Type-specific recent transactions. kind ∈ {deposit, withdraw, buy, sell, deposit_fiat, withdraw_fiat}."""
    path_map = {
        "deposit": ("core", "deposit/crypto/transactions"),
        "withdraw": ("core", "withdraw/crypto/transactions"),
        "buy": ("exchange", "buy/transactions"),
        "sell": ("exchange", "sell/transactions"),
        "deposit_fiat": ("core", "deposit/fiat/transactions"),
        "withdraw_fiat": ("core", "withdraw/fiat/transactions"),
    }
    if kind not in path_map:
        return {
            "error": True,
            "message": f"Unknown kind '{kind}'. Choose from {list(path_map)}.",
        }
    client = await NeoBankClient.current()
    service, path = path_map[kind]
    try:
        data = await client.get(service, path, page=1, pageSize=page_size)
    except httpx.HTTPError as e:
        return http_error(e)
    return {"kind": kind, "transactions": data}
