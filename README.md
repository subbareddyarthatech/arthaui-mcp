# Artha Chat Agent

Chat agent that lets users interact with the Neo Bank API via natural language.
Step 1 (this commit) sets up the app shell and Auth0 login. LLM tool dispatch and
Neo Bank API calls land in later steps, module by module.

## Stack

- **Backend:** Python FastAPI (validates Auth0 JWT, will host LLM + Neo Bank tool dispatch)
- **Frontend:** React + Vite + TypeScript + `@auth0/auth0-react` (Authorization Code + PKCE)
- **Auth:** Auth0 — the same access token the SPA receives is forwarded to the Neo Bank API

```
ArthaChatAgent/
├── backend/                    FastAPI
│   └── app/
│       ├── auth.py             Auth0 JWT verification (JWKS, audience, issuer)
│       ├── routes/me.py        protected /api/me — confirms token works
│       ├── routes/chat.py      /api/chat — LLM stub for now
│       └── neobank/client.py   forwards user JWT to Neo Bank API
└── frontend/                   React SPA
    └── src/
        ├── main.tsx            wraps app in <Auth0Provider>
        ├── components/LoginGate.tsx   shown when no session / expired
        ├── components/Chat.tsx        chat UI (sends Bearer token to backend)
        └── lib/api.ts          fetch wrapper attaching Auth0 access_token
```

## Prerequisites

- Python 3.11+
- Node 18+
- An Auth0 tenant + SPA Application + API (already configured for `arthamoneydev`)

### Auth0 application settings

In the Auth0 SPA application, make sure these URLs are listed (for local dev):

- **Allowed Callback URLs:** `http://localhost:5173`
- **Allowed Logout URLs:** `http://localhost:5173`
- **Allowed Web Origins:** `http://localhost:5173`

The API in Auth0 must have identifier (audience) `https://arthamoneydev.net`.

## Run the backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# .env is already populated with the Auth0 dev tenant values
uvicorn app.main:app --reload --port 8000
```

Smoke-test the protected endpoint after logging in via the frontend:

```powershell
# Grab an access_token from browser devtools (localStorage @@auth0spajs@@...) then:
curl http://localhost:8000/api/me -H "Authorization: Bearer <token>"
```

## Run the frontend

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 — you should see the **Log in** screen. After Auth0
redirects back, the chat UI loads and `Send` will hit the backend stub.

## Env files

- `backend/.env` — Auth0 domain/audience/issuer, plus placeholders for `NEOBANK_API_BASE_URL` and `OPENAI_API_KEY` (filled in later steps).
- `frontend/.env` — `VITE_CLIENT_ID`, `VITE_AUTHORITY`, `VITE_AUDIENCE`, `VITE_API_BASE_URL`.

## What's next

- **Step 2:** wire OpenAI function calling in `backend/app/routes/chat.py` with the first Neo Bank tool (e.g. *Get Deposit Address for USDT on ERC20*).
- Each subsequent module adds a tool definition to `backend/app/agent/tools.py` and a thin Neo Bank API call.
