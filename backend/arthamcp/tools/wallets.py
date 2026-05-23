"""Crypto wallet tools — list assets, deposit addresses, per-coin balance."""

import httpx

from ..neobank.client import NeoBankClient
from ._common import http_error, norm


async def _list_assets(client: NeoBankClient) -> list[dict]:
    data = await client.get("core", "wallets/crypto/deposit")
    assets: list[dict] = []
    for vault in data.get("wallets") or []:
        for a in vault.get("assets") or []:
            assets.append({**a, "_vaultId": vault.get("id")})
    return assets


def _find_asset(assets: list[dict], coin_code: str) -> dict | None:
    target = norm(coin_code)
    for a in assets:
        if norm(a.get("code")) == target:
            return a
    return None


async def list_crypto_wallets() -> dict:
    client = await NeoBankClient.current()
    try:
        data = await client.get("core", "wallets/crypto/deposit")
    except httpx.HTTPError as e:
        return http_error(e)
    out_assets = []
    for vault in data.get("wallets") or []:
        for a in vault.get("assets") or []:
            out_assets.append(
                {
                    "code": a.get("code"),
                    "name": a.get("name"),
                    "amount": a.get("amount"),
                    "amount_in_usd": a.get("amountInBase"),
                    "product_id": a.get("productId"),
                }
            )
    return {
        "total_in_base_amount": data.get("totalInBaseAmount"),
        "assets": out_assets,
    }


async def get_crypto_deposit_address(coin_code: str, network: str | None = None) -> dict:
    """Two-step: resolve coin -> productId, then GET the networks list."""
    coin = (coin_code or "").strip()
    requested_network = (network or "").strip()
    if not coin:
        return {"error": True, "message": "coin_code is required."}
    client = await NeoBankClient.current()
    try:
        assets = await _list_assets(client)
    except httpx.HTTPError as e:
        return http_error(e)
    asset = _find_asset(assets, coin)
    if not asset:
        return {
            "error": True,
            "message": f"No {coin.upper()} asset in this account.",
            "available_coins": [a.get("code") for a in assets],
        }
    product_id = asset.get("productId")
    if not product_id:
        return {"error": True, "message": f"Asset {coin} has no productId — cannot fetch networks."}

    try:
        networks = await client.get(
            "core", f"Vaults/wallets/{product_id}/crypto/deposit"
        )
    except httpx.HTTPError as e:
        return http_error(e)
    if not isinstance(networks, list) or not networks:
        return {"error": True, "message": f"No deposit networks available for {coin}."}

    available = [n.get("name") for n in networks if n.get("name")]
    chosen: dict | None = None
    if requested_network:
        target = norm(requested_network)
        for n in networks:
            if norm(n.get("name")) == target or norm(n.get("code")) == target:
                chosen = n
                break
        if not chosen:
            return {
                "error": True,
                "message": f"Network '{requested_network}' not available for {coin}.",
                "available_networks": available,
            }
    else:
        chosen = networks[0]

    address = chosen.get("address")
    if not address:
        return {
            "error": True,
            "message": (
                f"Deposit address for {coin} on {chosen.get('name')} is not yet generated. "
                "Contact support to provision it."
            ),
            "available_networks": available,
        }
    return {
        "coin": asset.get("code") or coin,
        "network": chosen.get("name"),
        "network_code": chosen.get("code"),
        "address": address,
        "min_limit": chosen.get("minLimit"),
        "max_limit": chosen.get("maxLimit"),
        "remarks_html": chosen.get("remarks"),
        "available_networks": available,
    }


async def get_coin_balance(coin_code: str) -> dict:
    coin = (coin_code or "").strip()
    if not coin:
        return {"error": True, "message": "coin_code is required."}
    client = await NeoBankClient.current()
    try:
        assets = await _list_assets(client)
    except httpx.HTTPError as e:
        return http_error(e)
    asset = _find_asset(assets, coin)
    if not asset:
        return {
            "error": True,
            "message": f"No {coin.upper()} asset.",
            "available_coins": [a.get("code") for a in assets],
        }
    return {
        "coin": asset.get("code"),
        "amount": asset.get("amount"),
        "amount_in_usd": asset.get("amountInBase"),
    }


async def get_total_balances() -> dict:
    """Per-asset breakdown of crypto holdings. Use get_account_summary for top-line totals."""
    return await list_crypto_wallets()
