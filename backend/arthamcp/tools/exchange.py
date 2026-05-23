"""Exchange tools (read-only quote only at v0.1).

NOTE: preview / execute buy/sell are NOT exposed in this MCP server. The execute payloads
in the source UI carry asset IDs and metadata fields that haven't been verified against
the live API. Add them later once cURLs from a working Buy / Sell flow confirm the contract.
"""

import httpx

from ..neobank.client import NeoBankClient
from ._common import http_error


async def get_exchange_quote(
    from_coin: str, to_coin: str, amount: float, type_: str = "buy"
) -> dict:
    """Live FX/exchange rate quote. `type_` is 'buy' (fiat->crypto) or 'sell' (crypto->fiat)."""
    from_coin = (from_coin or "").strip().upper()
    to_coin = (to_coin or "").strip().upper()
    if not from_coin or not to_coin or amount in (None, 0):
        return {"error": True, "message": "from_coin, to_coin, amount are required."}
    client = await NeoBankClient.current()
    try:
        rate = await client.get(
            "exchange",
            f"asset/ExchangeRate/{from_coin}/{to_coin}",
            fromAssetValue=amount,
            type=type_,
        )
    except httpx.HTTPError as e:
        return http_error(e)
    return {"from": from_coin, "to": to_coin, "amount": amount, "type": type_, "quote": rate}
