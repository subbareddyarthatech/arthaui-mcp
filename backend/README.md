# arthamcp

Hosted MCP server exposing Artha Money / Neo Bank capabilities (wallets, balances, deposit addresses, cards, recent activity) to any MCP-aware AI client — **Claude.ai web, Claude Desktop, Cursor, IDEs, internal tooling**. Multi-tenant: each end user authenticates via Auth0; the server validates and forwards their token to Neo Bank without storing it.

v0.1 ships **read-only tools**. Buy / sell / withdraw execution is deferred (see Roadmap).

## Architecture

```
MCP client (Claude.ai / Desktop / Cursor)
  │ 1. GET /.well-known/oauth-protected-resource     → discovers Auth0 as the issuer
  │ 2. Auth0 OAuth 2.1 + PKCE                        → user logs in, client gets JWT
  │ 3. MCP requests with Authorization: Bearer <JWT>
  ▼
arthamcp (this server, hosted on Railway / Cloud Run / ...)
  │ - Auth0TokenVerifier validates the JWT (JWKS, audience, issuer, exp)
  │ - get_token_and_sub() reads the validated token from the request contextvar
  │ - NeoBankClient forwards the same JWT to the right Neo Bank microservice
  ▼
Neo Bank microservices (devcoreapi / devexchangeapi / devcardapi ...)
```

No tokens are persisted on the server. Each request authenticates itself.

## Tools (10)

| Tool | What it does |
|---|---|
| `list_crypto_wallets` | Per-asset crypto balances + USD value + total |
| `get_crypto_deposit_address` | Address (+ min/max + remarks) for `(coin_code, network)` |
| `get_coin_balance` | Balance of a single coin |
| `get_total_balances` | Per-asset breakdown + grand total |
| `get_account_summary` | Top-line Crypto / Fiat KPIs |
| `list_cards` | Virtual + physical cards with balances |
| `list_recent_activity` | Cross-type recent transactions |
| `list_recent_transactions` | Type-specific recent transactions |
| `get_announcements` | Dashboard notices |
| `get_exchange_quote` | Live FX/exchange quote (no order placed) |

## One-time Auth0 setup

For OAuth 2.1 with dynamic clients (so Claude.ai can connect with zero manual steps):

1. Auth0 Dashboard → **Settings → Advanced → OIDC Dynamic Application Registration** → enable.
2. (Optional but recommended) **Settings → Advanced → Promote Connections to Domain Level** so all your social/db connections work for dynamically registered clients.
3. Confirm the Neo Bank API (`https://arthamoneydev.net`) exists under **APIs** and has **RBAC + Allow Offline Access** enabled if you want refresh tokens.

That's all you need on the Auth0 side — MCP clients register themselves at runtime via Auth0's `/oidc/register` endpoint and request tokens with `audience=https://arthamoneydev.net`.

## Deploy to Railway

1. Push this repo to GitHub.
2. railway.com → **New Project** → **Deploy from GitHub repo** → pick this repo, set the root directory to `backend/`.
3. Railway detects `Dockerfile` and builds automatically. (Or it uses `railway.json` — same result.)
4. After first deploy, copy the public URL (e.g. `https://arthamcp-production.up.railway.app`).
5. In Railway's **Variables** tab, set:

   | Name | Value |
   |---|---|
   | `AUTH0_DOMAIN` | `arthamoneydev.us.auth0.com` |
   | `AUTH0_AUDIENCE` | `https://arthamoneydev.net` |
   | `PUBLIC_URL` | `https://<your-service>.up.railway.app` |
   | `NEOBANK_CORE_URL` | `https://devcoreapi.artha.work` |
   | `NEOBANK_EXCHANGE_URL` | `https://devexchangeapi.artha.work` |
   | `NEOBANK_CARDS_URL` | `https://devcardapi.artha.work` |
   | `NEOBANK_BANKS_URL` | `https://devbankapi.artha.work` |
   | `NEOBANK_PAYMENTS_URL` | `https://devpaymentsapi.artha.work` |

   `PORT`, `HOST` — Railway injects PORT; HOST defaults to `0.0.0.0` (the entry point reads it).

6. Trigger a redeploy. Healthcheck hits `/.well-known/oauth-protected-resource` and should return 200 once ready.

### Verify deployment

```bash
curl https://<your-service>.up.railway.app/.well-known/oauth-protected-resource
# Expected: {"resource":"https://<your-service>.up.railway.app","authorization_servers":["https://arthamoneydev.us.auth0.com/"], ...}

curl -i -X POST https://<your-service>.up.railway.app/mcp -H 'Content-Type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"initialize"}'
# Expected: HTTP/1.1 401 Unauthorized   (good — auth is enforced)
```

## Connect from MCP clients

### Claude.ai (web)

Settings → **Connectors** → **Add MCP Server** → paste `https://<your-service>.up.railway.app/mcp`. Claude opens a browser tab to Auth0, you log in, redirect back, connector turns green. Tools show up in the chat tools picker.

### Claude Desktop

`%APPDATA%\Claude\claude_desktop_config.json` (Windows) / `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):

```json
{
  "mcpServers": {
    "artha": {
      "url": "https://<your-service>.up.railway.app/mcp"
    }
  }
}
```

Restart Claude Desktop. First tool call triggers the OAuth dance.

### Cursor

Settings → MCP → Add Server → URL `https://<your-service>.up.railway.app/mcp` → Save → click the connector to start the OAuth dance.

## Local development

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .

# Copy .env.example → .env and fill in AUTH0_DOMAIN, AUTH0_AUDIENCE, PUBLIC_URL=http://localhost:8000
arthamcp-http
```

Then point an MCP client at `http://localhost:8000/mcp`. Note: local URLs don't satisfy Auth0's HTTPS-only callback rules for production tenants — for end-to-end OAuth testing, deploy to Railway and test there.

### Stdio (legacy / debug only)

```powershell
$env:ARTHA_ACCESS_TOKEN = "<paste a valid Auth0 access token>"
arthamcp
```

This bypasses OAuth and uses the env-var token directly. Useful for hitting tools from CLI / scripts.

## Architecture details

```
backend/
├── Dockerfile           Production image
├── railway.json         Railway deploy config
├── pyproject.toml       Package metadata + deps (mcp, httpx, pyjwt, ...)
├── arthamcp/
│   ├── server.py        FastMCP factory + tool registrations
│   ├── http_main.py     OAuth 2.1 resource server entry (Railway / hosted)
│   ├── stdio_main.py    Stdio entry (local dev with env-var token)
│   ├── config.py        pydantic-settings
│   ├── auth/
│   │   ├── verifier.py  Auth0TokenVerifier (JWKS-based JWT validation)
│   │   └── current.py   get_token_and_sub() — reads from request contextvar
│   ├── neobank/client.py  Multi-microservice HTTP client; idempotency hashing
│   └── tools/
│       ├── wallets.py
│       ├── dashboard.py
│       └── exchange.py
└── scripts/
    └── smoke_stdio.py   Drive the stdio server with a real MCP client
```

## Roadmap

- **Execution tools** (`preview_buy/sell/withdraw` + confirmation token + `execute_*`) — held back until live UI cURLs confirm the payload shapes (the source UI repo's path strings disagree with the deployed API on multiple endpoints).
- **Resources** (`mcp://artha/wallet/USDT`) — read-only assets exposed as MCP resources for clients that prefer them over tool calls.
- **MCP Prompts** — pre-canned natural-language workflows (e.g. "audit my last 30 days").
