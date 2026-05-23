"""FastMCP server factory — builds the MCP server with Artha tools registered.

Two entry points call this factory with different transport / auth settings:
- stdio_main.py: no auth (token from env var for local dev)
- http_main.py: AuthSettings + Auth0TokenVerifier for OAuth 2.1 resource server mode
"""

from typing import Annotated

from mcp.server.auth.provider import TokenVerifier
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .tools import dashboard, exchange, wallets


def create_mcp(
    *,
    token_verifier: TokenVerifier | None = None,
    auth_settings: AuthSettings | None = None,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> FastMCP:
    mcp = FastMCP(
        "arthamcp",
        token_verifier=token_verifier,
        auth=auth_settings,
        host=host,
        port=port,
    )
    _register_tools(mcp)
    return mcp


def _register_tools(mcp: FastMCP) -> None:
    # ─────────────────────────────────────────────────────── Wallets ──

    @mcp.tool()
    async def list_crypto_wallets() -> dict:
        """List the user's crypto assets with amounts, USD value, and the total. Read-only."""
        return await wallets.list_crypto_wallets()

    @mcp.tool()
    async def get_crypto_deposit_address(
        coin_code: Annotated[str, Field(description="Coin code, e.g. USDT, BTC, ETH.")],
        network: Annotated[
            str | None,
            Field(description="Optional network name, e.g. ERC20, TRC20, BEP20."),
        ] = None,
    ) -> dict:
        """Get the user's crypto deposit address for a coin on a specific network. Read-only."""
        return await wallets.get_crypto_deposit_address(coin_code, network)

    @mcp.tool()
    async def get_coin_balance(
        coin_code: Annotated[str, Field(description="Coin code, e.g. USDT.")],
    ) -> dict:
        """Available balance for a single coin (amount + USD equivalent). Read-only."""
        return await wallets.get_coin_balance(coin_code)

    @mcp.tool()
    async def get_total_balances() -> dict:
        """Per-asset breakdown of the user's crypto holdings + grand total. Read-only."""
        return await wallets.get_total_balances()

    # ───────────────────────────────────────────────────── Dashboard ──

    @mcp.tool()
    async def get_announcements() -> dict:
        """Latest announcements / notices shown on the user's dashboard. Read-only."""
        return await dashboard.get_announcements()

    @mcp.tool()
    async def get_account_summary() -> dict:
        """High-level account KPIs (Crypto Balance, Fiat Balance, counts). Read-only."""
        return await dashboard.get_account_summary()

    @mcp.tool()
    async def list_cards(
        page_size: Annotated[int, Field(ge=1, le=50)] = 50,
    ) -> dict:
        """User's payment cards (virtual + physical) with balances and status. Read-only."""
        return await dashboard.list_cards(page_size)

    @mcp.tool()
    async def list_recent_activity(
        page_size: Annotated[int, Field(ge=1, le=50)] = 6,
    ) -> dict:
        """Recent transactions across ALL types. Read-only."""
        return await dashboard.list_recent_activity(page_size)

    @mcp.tool()
    async def list_recent_transactions(
        kind: Annotated[
            str,
            Field(description="One of: deposit, withdraw, buy, sell, deposit_fiat, withdraw_fiat."),
        ],
        page_size: Annotated[int, Field(ge=1, le=50)] = 10,
    ) -> dict:
        """Recent transactions filtered to one transaction type. Read-only."""
        return await dashboard.list_recent_transactions(kind, page_size)

    # ──────────────────────────────────────────────────────── Exchange ──

    @mcp.tool()
    async def get_exchange_quote(
        from_coin: Annotated[str, Field(description="Source asset code.")],
        to_coin: Annotated[str, Field(description="Destination asset code.")],
        amount: Annotated[float, Field(gt=0)],
        type_: Annotated[
            str,
            Field(pattern=r"^(buy|sell)$", description="'buy' (fiat->crypto) or 'sell' (crypto->fiat)."),
        ] = "buy",
    ) -> dict:
        """Live exchange-rate quote (no order placed). Read-only."""
        return await exchange.get_exchange_quote(from_coin, to_coin, amount, type_)
