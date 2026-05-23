# arthadev-mcp

Local MCP server that lets Claude Code (and Cursor, IDEs) **work in the Artha User UI codebase**:
- scaffold new modules, routes, API services, redux actions, components in the project's exact conventions,
- patch existing files in conventional ways (extend a slice, add i18n keys, remove a function, wrap a route guard, gate behind a feature flag, register a new module wherever it has to be registered),
- introspect the repo (modules, routes, screens, API clients, design tokens, feature flags) so Claude doesn't grep the codebase from scratch each session.

Two run modes:
- **Local stdio** (default) — child process of Claude Code on each dev's machine. Reads + writes the local clone. Zero credentials.
- **Hosted HTTP** (Railway / Cloud Run) — OAuth 2.1 resource server. Devs connect from Claude.ai / Claude Desktop / Cursor with their own Auth0 token. **Filesystem writes are refused** — tools return artifacts and Claude applies them locally via its built-in Write/Edit.

## Tools (26)

### Local git
| Tool | What it answers |
|---|---|
| `current_branch` | "What branch am I on, is it dirty, am I ahead/behind?" |
| `recent_commits` | "What are the last 10 commits on this branch?" |

### Repo introspection — context for codegen
| Tool | What it answers |
|---|---|
| `repo_overview` | "Quick overview of the app — framework, modules, key libs." |
| `list_modules` | "What feature modules exist? Which have routes / services / reducers?" |
| `get_module` | "Detailed breakdown of `wallets` — files, services, components, API calls." |
| `get_screen_brief` | **One-call context for modifying a screen.** Returns file + imports + hooks + dispatched actions + API calls + child components + routes pointing here. Use BEFORE Read/Grep when starting a modification. |
| `list_routes` | "Every route declared in the app, with component identifiers and lazy imports." |
| `find_components` | "Where's the `Vault*` component?" |
| `list_api_clients` | "Which Neo Bank microservices does the app talk to?" |
| `find_api_calls` | "Where do we hit `depositcrypto`?" |
| `list_feature_flags` | "Every `VITE_*` flag in use + occurrence count + sample files." |
| `get_design_system` | Tailwind tokens + CSS variables from `src/themes/*` and `src/input.css` + icon sprite classes from `src/index.css` + per-tenant themes. |

### Scaffolds (create new files)
All scaffold tools default to **dry-run**: they return the file content as `artifacts`. Pass `apply: true` to actually write. Templates mirror the conventions of existing modules (`ProtectedRoute` wrapper, lazy + `withSuspense`, RTK `createSlice`, `{loading, data}` state shape).

| Tool | What it creates |
|---|---|
| `scaffold_module` | New `src/modules/<name>/` skeleton: routesConfig, index, Layout, httpServices, optional reducer, components/. |
| `scaffold_route` | New child route in a module's routesConfig + a `components/<Name>.jsx` stub. |
| `scaffold_api_service` | New async function in `httpServices.js` — picks the right apisauce client by URL prefix (core / exchange / cards / banks / payments / loyalty). |
| `scaffold_redux_action` | New synchronous action on `<module>.reducer.js` — patches `initialState`, the `reducers:{}` block, AND the named-export destructure. |
| `scaffold_component` | New JSX component file. Kinds: `page` (default), `card`, `form` (uses AntD `Form`). |

### Integration patchers (wire a new module into app-wide files)
| Tool | What it patches |
|---|---|
| `register_module_in_app_routes` | `src/core/layout/appRoutes.jsx` — destructure + Promise.all + additionalModuleRoutes spread. |
| `register_reducer_in_store` | `src/store/index.js` — import + combineReducers entry. |
| `add_navigation_entry` | `src/core/layout/header.jsx` mobile nav block. Desktop sidebar is tenant-themed; intentionally not handled here. |

### Modification mutators (patch existing files in conventional ways)
Refuse with a structured error if expected anchors are missing.

| Tool | What it patches |
|---|---|
| `add_redux_state_field` | Append a slot to `initialState` in a module's `*.reducer.js` (brace-balanced). |
| `add_redux_async_thunk` | Add `createAsyncThunk` + pending/fulfilled/rejected `extraReducers` cases. Patches imports, initialState slot, thunk definition, builder cases. |
| `add_translation_keys` | Insert dot-path keys into every `public/locales/<locale>/translation.json`. |
| `remove_function` | Delete an exported function from a JS/JSX file + report remaining callers. Refuses if function can't be unambiguously located. |
| `wrap_route_with_guard` | Wrap a route's `element:` JSX/`withSuspense(...)` with an extra guard component (e.g. `KycRequired`). Adds the import too. |
| `add_feature_flag_gate` | Wrap a JSX element with `{flag_expression && (...)}`. Refuses if the anchor is ambiguous. |

## Setup — local stdio (for individual devs)

### 1. Install

From the cloned repo:

```powershell
cd devmcp
pip install -e .
```

### 2. Configure Claude Code

Add to `~/.claude.json` (Windows: `C:\Users\<you>\.claude.json`):

```json
{
  "mcpServers": {
    "arthadev": {
      "command": "D:\\Workspace\\ArthaChatAgent\\backend\\.venv\\Scripts\\arthadev-mcp.exe",
      "env": {
        "LOCAL_REPO_PATH": "D:\\Workspace\\Web\\User"
      }
    }
  }
}
```

**That's the only config.** `LOCAL_REPO_PATH` points at the cloned User repo. Everything else is derived from the filesystem.

If `arthadev-mcp` is on PATH (the venv is activated), you can use `"command": "arthadev-mcp"` instead of the absolute path.

Restart Claude Code. Try: *"Use arthadev to give me a brief of the wallets module."*

### 3. Cursor / Claude Desktop

Same JSON block, in the respective MCP config file. The server doesn't care which client connects.

## Setup — hosted HTTP (Railway)

Use this when you want a single shared MCP URL devs can plug into Claude.ai / Cursor / Claude Desktop. **Filesystem writes are intentionally disabled** in this mode — every codegen tool returns artifacts; Claude applies them to the dev's local clone via its built-in Write/Edit.

### 1. Register a Repo Auth Token

If your User UI repo is private (it is), you need a read-only credential the container uses to `git clone` on boot.

- **Azure DevOps:** generate a PAT with **Code (Read)** scope. Construct the URL like `https://anything:<pat>@dev.azure.com/<org>/<project>/_git/<repo>`.
- **GitHub:** generate a fine-grained token with **Contents (Read)** scope. Construct `https://x-access-token:<token>@github.com/<owner>/<repo>.git`.

This is **separate from the Auth0 token** that devs use to call the server. The repo token is only the container's bootstrap credential.

### 2. Push this repo to GitHub

Railway needs to pull the arthadev-mcp source code. Push this repo (or a subset containing `devmcp/`) to a GitHub repo.

### 3. Create the Railway service

[railway.com](https://railway.com) → **New Project** → **Deploy from GitHub repo** → pick the repo. In *Settings → Source*, set **Root Directory** to `devmcp`. Railway detects the Dockerfile.

### 4. Configure env vars

In Railway's *Variables* tab:

| Name | Value | Notes |
|---|---|---|
| `HOSTED_MODE` | `true` | Already set in the Dockerfile; this lets you override if needed. |
| `AUTH0_DOMAIN` | `arthamoneydev.us.auth0.com` | Tenant. |
| `AUTH0_AUDIENCE` | `https://arthamoneydev.net` | Same audience as arthamcp (any Auth0 user with a valid Neo Bank token can use these tools). |
| `PUBLIC_URL` | `https://<your-service>.up.railway.app` | Set after the first deploy, then redeploy. Published in `/.well-known/oauth-protected-resource`. |
| `REPO_GIT_URL` | `https://anything:<pat>@dev.azure.com/<org>/<project>/_git/User` (or your GitHub equivalent) | Cloned on container start. |
| `REPO_BRANCH` | `develop` (or `main`) | Branch to clone. Default: `develop`. |
| `LOCAL_REPO_PATH` | `/app/userrepo` | Where the entrypoint clones into. Already defaulted. |

`PORT` is injected by Railway automatically.

### 5. Deploy

Trigger the first deploy. Wait for the healthcheck (hits `/.well-known/oauth-protected-resource`) to pass. Once you see the public URL, set `PUBLIC_URL` to it and redeploy.

### 6. Verify

```bash
curl https://<your-service>.up.railway.app/.well-known/oauth-protected-resource
# Expected: {"resource":"https://<service>.up.railway.app","authorization_servers":["https://arthamoneydev.us.auth0.com/"],"bearer_methods_supported":["header"]}

curl -i -X POST https://<your-service>.up.railway.app/mcp -H 'Content-Type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"initialize"}'
# Expected: HTTP/1.1 401 Unauthorized   (good — Auth0 token required)
```

### 7. Connect from MCP clients

- **Claude.ai web** — Settings → Connectors → Add MCP Server → paste `https://<service>.up.railway.app/mcp`. Browser opens to Auth0, you log in, connector turns green.
- **Claude Desktop / Cursor** — `mcpServers` JSON entry with `"url": "https://<service>.up.railway.app/mcp"`.

### Updating the repo snapshot

The container only clones on boot. To refresh after the User UI repo changes: **redeploy the Railway service** (button or push a no-op commit). For automatic refresh, hook a GitHub/ADO webhook to Railway's redeploy endpoint.

### Why writes are disabled in hosted mode

A hosted server cannot write to a dev's local machine. If `apply: true` is called, the tool refuses with a clear error: *"Hosted mode: server cannot write to your filesystem. Use the returned artifacts and apply each one with the built-in Write/Edit tool on your local clone."* Claude reads the artifacts and uses its own Edit tool to apply them — which means the diff shows up in VS Code's UI for you to accept/reject.

## Architecture

```
arthadev_mcp/
├── server.py             FastMCP factory + tool registrations
├── stdio_main.py         Local entry point (stdio, no auth)
├── http_main.py          Hosted entry point (streamable HTTP + Auth0 OAuth)
├── config.py             pydantic-settings — LOCAL_REPO_PATH + Auth0 + HOSTED_MODE
├── auth/
│   └── verifier.py       Auth0 JWT verifier (mirrors arthamcp pattern)
├── git/
│   └── local.py          Subprocess to `git` against LOCAL_REPO_PATH
├── repo/                 Live repo introspection
│   ├── _fs.py            File walker + grep (skips node_modules / .git / dist)
│   ├── overview.py       repo_overview, list_feature_flags
│   ├── modules.py        list_modules, get_module
│   ├── routes.py         list_routes (regex-parses routesConfig.{js,jsx})
│   ├── components.py     find_components (with prop-signature hint)
│   ├── api_calls.py      find_api_calls, list_api_clients
│   ├── design.py         get_design_system (Tailwind + CSS vars + icons + tenant themes)
│   └── screen.py         get_screen_brief (one-call modification context)
└── codegen/              Code generation (writes files when apply=true)
    ├── _templates.py     JSX/JS string templates + URL→client picker
    ├── _writer.py        Artifact + safe writer (refuses overwrite without force)
    ├── module.py         scaffold_module
    ├── route.py          scaffold_route
    ├── api_service.py    scaffold_api_service
    ├── redux.py          scaffold_redux_action
    ├── component.py      scaffold_component
    ├── register_routes.py register_module_in_app_routes
    ├── register_store.py  register_reducer_in_store
    ├── register_nav.py    add_navigation_entry
    ├── redux_extend.py    add_redux_state_field, add_redux_async_thunk
    ├── i18n.py            add_translation_keys
    ├── remove_function.py remove_function (with caller scan)
    ├── route_guard.py     wrap_route_with_guard
    └── feature_flag.py    add_feature_flag_gate
```

No JS parser, no external services — just regex + file walk against the local clone. Enough for the codebase's regular patterns. When patterns are too irregular (forms, tables, tabs), the tools refuse cleanly and Claude falls back to `Read` + `Edit` with `get_screen_brief` context.

## Typical workflow in Claude Code

> "I need to add a `referralsTracking` module with a progress page."

1. Claude calls `list_modules` (clash check).
2. `scaffold_module(name="referralsTracking")` → dry-run; you approve.
3. `scaffold_module(..., apply=true)` → 6 files created.
4. `scaffold_api_service(module="referralsTracking", function_name="fetchProgress", method="get", url="referrals/progress", apply=true)`.
5. `scaffold_redux_action(module="referralsTracking", action_name="setProgress", slice_key="progress", apply=true)`.
6. `scaffold_route(module="referralsTracking", path="progress", component_name="ProgressPage", apply=true)`.
7. `register_module_in_app_routes(module="referralsTracking", apply=true)`.
8. `register_reducer_in_store(module="referralsTracking", apply=true)`.
9. (Optional) `add_navigation_entry(path="/referrals-tracking", label="Referrals", icon_class="rewards-menu", apply=true)`.
10. Claude fills in the actual UI / data wiring in the generated stubs.

> "Fix the issue on the wallets right panel."

1. Claude calls `get_screen_brief(name_or_path="VaultsRightpannel")` → one shot: file path + imports + hooks + dispatched actions + API calls + child components + routes pointing here.
2. Claude reads the source for the actual fix logic (no greping needed — it already knows what to look at).
3. Claude uses built-in `Edit` to apply the fix.

## Deferred (need an AST library — won't ship as regex hacks)

- `add_form_field`, `add_table_column`, `add_kpi_card`, `add_tab` — per-screen structure varies too much.
- `add_dispatch_in_effect` — modifying an existing `useEffect` body safely.
- `rename_symbol`, `replace_function_body`, `wrap_jsx` — scope/bounds analysis is unsafe without an AST.

For these, Claude uses `get_screen_brief` → `Read` → `Edit` with full context.

## Roadmap

- **Desktop sidebar** — needs recon on tenant theme conventions.
- **MCP Prompts** — pre-canned workflows so `/add-feature <name>` chains the right scaffold + register tools.
