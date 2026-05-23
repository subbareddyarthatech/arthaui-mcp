"""FastMCP server exposing Artha dev state — git + repo introspection + codegen.

Local-only: every tool operates on the cloned repo at LOCAL_REPO_PATH.
"""

from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .codegen import (
    api_service as cg_api_service,
    component as cg_component,
    feature_flag as cg_flag,
    i18n as cg_i18n,
    module as cg_module,
    redux as cg_redux,
    redux_extend as cg_redux_ext,
    register_nav as cg_nav,
    register_routes as cg_routes,
    register_store as cg_store,
    remove_function as cg_remove,
    route as cg_route,
    route_guard as cg_guard,
)
from .git import local as git_local
from .repo import api_calls, components, design, modules as repo_modules, overview, routes, screen as repo_screen


def create_mcp(
    *,
    token_verifier=None,
    auth_settings=None,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> FastMCP:
    mcp = FastMCP(
        "arthadev-mcp",
        token_verifier=token_verifier,
        auth=auth_settings,
        host=host,
        port=port,
    )
    _register_tools(mcp)
    return mcp


def _register_tools(mcp: FastMCP) -> None:
    # ────────────────────────────────────────────────────────── Local git ──

    @mcp.tool()
    async def current_branch() -> dict:
        """Local git: current branch name, HEAD SHA, ahead/behind upstream, dirty file count. Read-only."""
        return await git_local.current_branch()

    @mcp.tool()
    async def recent_commits(
        n: Annotated[int, Field(ge=1, le=50, description="How many recent commits.")] = 10,
    ) -> dict:
        """Local git: recent commits on the current branch (sha, author, date, subject). Read-only."""
        return await git_local.recent_commits(n)

    # ───────────────────────────────────────────────────── Repo (live) ──

    @mcp.tool()
    def repo_overview() -> dict:
        """High-level view of the User repo: framework, scripts, key libs, modules. Read-only.

        Read this FIRST when starting work on the repo — gives Claude the lay of the land
        without parsing CLAUDE.md or package.json by hand.
        """
        return overview.repo_overview()

    @mcp.tool()
    def list_feature_flags() -> dict:
        """Every VITE_* feature flag actually referenced in the code, with occurrence count + sample files. Read-only."""
        return overview.list_feature_flags()

    @mcp.tool()
    def list_modules() -> dict:
        """List every feature module under src/modules/ with a quick file-presence breakdown. Read-only."""
        return repo_modules.list_modules()

    @mcp.tool()
    def get_module(
        name: Annotated[str, Field(description="Module name (matches dir under src/modules/), e.g. 'wallets'.")],
    ) -> dict:
        """Detailed breakdown of one module: route files, service files, reducers, components, API calls. Read-only."""
        return repo_modules.get_module(name)

    @mcp.tool()
    def list_routes() -> dict:
        """Every route declared in `routesConfig.{js,jsx}` files — path + component identifier + lazy import source. Read-only.

        Use to answer 'what URL routes to component X?' or 'show me all wallet routes'.
        """
        return routes.list_routes()

    @mcp.tool()
    def find_components(
        query: Annotated[str, Field(description="Case-insensitive substring of the component filename.")],
        limit: Annotated[int, Field(ge=1, le=100)] = 30,
    ) -> dict:
        """Find UI components by filename. Searches core/shared, core/skeleton, and module components. Read-only."""
        return components.find_components(query, limit)

    @mcp.tool()
    def find_api_calls(
        endpoint_substring: Annotated[
            str,
            Field(description="Substring of the API URL to find usages of, e.g. 'wallets/crypto/deposit'."),
        ],
        limit: Annotated[int, Field(ge=1, le=200)] = 50,
    ) -> dict:
        """Locate every call into a Neo Bank microservice whose URL matches the substring. Read-only.

        Use to answer 'where do we hit this endpoint?' or 'find every place we call /Vaults/...'.
        """
        return api_calls.find_api_calls(endpoint_substring, limit)

    @mcp.tool()
    def list_api_clients() -> dict:
        """List the apisauce client identifiers declared in src/api/httpClient.js. Read-only.

        Use to understand which Neo Bank microservices the app talks to (core / exchange / banks / cards / payments / loyalty).
        """
        return api_calls.list_api_clients()

    @mcp.tool()
    def get_design_system() -> dict:
        """Tailwind theme tokens (colors, fonts, radii) + CSS variables from src/index.css + tenant themes. Read-only.

        Use to answer 'what colors / spacing tokens are available?' or 'how do I theme component X?'.
        """
        return design.get_design_system()

    # ──────────────────────────────────────────── Codegen (writes code) ──
    # All scaffold_* tools default to dry-run: they return file artifacts as
    # `[{path, action, content}, ...]`. The IDE-native flow is for the caller
    # (Claude) to read those artifacts and apply each one via its built-in
    # Write / Edit tool — that surfaces a proper diff view in VS Code. Only
    # pass apply=true when the user explicitly asks for direct writes.

    @mcp.tool()
    def scaffold_module(
        name: Annotated[str, Field(description="Module name in camelCase, e.g. 'referralsTracking'.")],
        with_reducer: Annotated[bool, Field(description="Include a Redux Toolkit slice file.")] = True,
        apply: Annotated[
            bool,
            Field(
                description=(
                    "Leave false (default) and apply each returned artifact via the built-in "
                    "Write/Edit tool so the user gets a diff view. Only set true when the "
                    "caller explicitly wants direct writes with no diff."
                ),
            ),
        ] = False,
        force: Annotated[bool, Field(description="If true, overwrite existing module files.")] = False,
    ) -> dict:
        """Scaffold a new feature module skeleton (routesConfig, index, Layout, httpServices, reducer, components/).

        Mirrors the conventions of existing modules: ProtectedRoute wrapper, lazy + withSuspense
        children, RTK createSlice with {loading, data} state shape. The scaffold does NOT touch
        src/core/layout/appRoutes.jsx — register the module there manually.
        """
        return cg_module.scaffold_module(name, with_reducer=with_reducer, apply=apply, force=force)

    @mcp.tool()
    def scaffold_route(
        module: Annotated[str, Field(description="Module name (must already exist).")],
        path: Annotated[str, Field(description="URL segment for the new route, e.g. 'progress' or ':id'.")],
        component_name: Annotated[str, Field(description="Component identifier (PascalCase), e.g. 'ProgressPage'.")],
        component_kind: Annotated[str, Field(description="page | card | form")] = "page",
        apply: Annotated[bool, Field()] = False,
        force: Annotated[bool, Field()] = False,
    ) -> dict:
        """Add a new child route to a module's routesConfig and create the component stub.

        Inserts both the `lazy(...)` declaration and the `{path, element}` entry in the first
        children array, plus a JSX stub in components/.
        """
        return cg_route.scaffold_route(
            module, path, component_name, component_kind=component_kind, apply=apply, force=force
        )

    @mcp.tool()
    def scaffold_api_service(
        module: Annotated[str, Field(description="Module name.")],
        function_name: Annotated[str, Field(description="Exported function name (camelCase).")],
        method: Annotated[str, Field(description="HTTP method: get, post, put, delete.")],
        url: Annotated[str, Field(description="API path (no leading slash), e.g. 'wallets/crypto/deposit'.")],
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Append an async function to the module's httpServices.js — picks the right apisauce client by URL prefix.

        Conventions: try/await/throw + return the response. If httpServices.js doesn't exist
        it's created with the import.
        """
        return cg_api_service.scaffold_api_service(module, function_name, method, url, apply=apply)

    @mcp.tool()
    def scaffold_redux_action(
        module: Annotated[str, Field(description="Module name.")],
        action_name: Annotated[str, Field(description="Reducer name (camelCase), e.g. 'setProgress'.")],
        slice_key: Annotated[str, Field(description="State key the action writes to, e.g. 'progress'.")],
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Add a synchronous reducer action to <module>.reducer.js (RTK createSlice convention).

        Adds an entry to `initialState`, the `reducers: {}` block, AND the named-export destructure.
        Use the project's {data, loading} payload shape.
        """
        return cg_redux.scaffold_redux_action(module, action_name, slice_key, apply=apply)

    @mcp.tool()
    def scaffold_component(
        module: Annotated[str, Field(description="Module name (must already exist).")],
        name: Annotated[str, Field(description="Component name (PascalCase preferred).")],
        kind: Annotated[str, Field(description="page | card | form")] = "page",
        subdir: Annotated[str, Field(description="Subdir under the module (default 'components').")] = "components",
        props: Annotated[
            list[str] | None,
            Field(description="Optional list of prop names to destructure in the signature."),
        ] = None,
        apply: Annotated[bool, Field()] = False,
        force: Annotated[bool, Field()] = False,
    ) -> dict:
        """Create a standalone component file (page, card, or form) following project conventions."""
        return cg_component.scaffold_component(
            module, name, kind=kind, subdir=subdir, props=props, apply=apply, force=force
        )

    # ─────────────────────────────────────── Integration patchers ──
    # Patch existing app-wide files in place to integrate a new feature.
    # All refuse with a structured error if expected anchors aren't found
    # (so Claude can fall back to Edit instead of a silent half-patch).

    @mcp.tool()
    def register_module_in_app_routes(
        module: Annotated[str, Field(description="Module name (must already exist on disk).")],
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Wire a module into src/core/layout/appRoutes.jsx.

        Three-spot patch: adds the destructured var, the dynamic import in Promise.all,
        and the spread inside additionalModuleRoutes. Refuses if anchors are missing.
        """
        return cg_routes.register_module_in_app_routes(module, apply=apply)

    @mcp.tool()
    def register_reducer_in_store(
        module: Annotated[str, Field(description="Module name with a *.reducer.js file.")],
        store_key: Annotated[
            str | None,
            Field(description="Key under combineReducers (default: module name)."),
        ] = None,
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Wire a module's reducer into src/store/index.js (import + combineReducers entry)."""
        return cg_store.register_reducer_in_store(module, store_key=store_key, apply=apply)

    @mcp.tool()
    def get_screen_brief(
        name_or_path: Annotated[
            str,
            Field(description="Screen / component name or repo-relative path, e.g. 'VaultsRightpannel' or 'src/modules/wallets/index.jsx'."),
        ],
    ) -> dict:
        """One-call context for modifying a screen.

        Returns the file path + imports + hooks (useState/useSelector/useDispatch/useEffect)
        + dispatched action names + API calls made + child components + routes pointing at it.
        Use this BEFORE Read/Grep when starting work on a screen — saves multiple round trips.
        """
        return repo_screen.get_screen_brief(name_or_path)

    @mcp.tool()
    def add_redux_state_field(
        module: Annotated[str, Field(description="Module name.")],
        slice_key: Annotated[str, Field(description="State key to add to initialState.")],
        default_value: Annotated[str, Field(description="JS expression for the default; e.g. 'null', '[]', '0'.")] = "null",
        loading: Annotated[bool, Field(description="If true, store as `{loading, data}` per project convention.")] = True,
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Extend an existing slice's initialState with a new field (uses brace-balanced patching)."""
        return cg_redux_ext.add_redux_state_field(
            module, slice_key, default_value=default_value, loading=loading, apply=apply
        )

    @mcp.tool()
    def add_redux_async_thunk(
        module: Annotated[str, Field(description="Module name.")],
        thunk_name: Annotated[str, Field(description="Exported thunk name (camelCase).")],
        service_function: Annotated[str, Field(description="Name of the function in httpServices.js this thunk calls.")],
        slice_key: Annotated[
            str | None,
            Field(description="State key to write into; defaults to a derived name from thunk_name."),
        ] = None,
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Add createAsyncThunk + extraReducers (pending / fulfilled / rejected) cases to a slice.

        Patches: createAsyncThunk import, service-function import, initialState slot, thunk definition,
        extraReducers builder cases.
        """
        return cg_redux_ext.add_redux_async_thunk(
            module, thunk_name, service_function, slice_key=slice_key, apply=apply
        )

    @mcp.tool()
    def add_translation_keys(
        keys: Annotated[
            dict[str, str],
            Field(description="Dict of dot-paths -> English text, e.g. {'profile.title': 'My Profile'}."),
        ],
        locales: Annotated[
            list[str] | None,
            Field(description="Specific locales (default: all locales under public/locales/)."),
        ] = None,
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Insert keys into i18next translation.json files for each locale.

        Uses the English value across all locales by default — translators replace later.
        """
        return cg_i18n.add_translation_keys(keys, locales=locales, apply=apply)

    @mcp.tool()
    def remove_function(
        file_path: Annotated[str, Field(description="Repo-relative path of the file containing the function.")],
        function_name: Annotated[str, Field(description="Function or `export const` name to delete.")],
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Delete an exported function from a JS/JSX file + report any remaining callers.

        Best-effort without AST. Refuses if the function can't be unambiguously located.
        The result includes a `remaining_callers` list so Claude can update or warn about them.
        """
        return cg_remove.remove_function(file_path, function_name, apply=apply)

    @mcp.tool()
    def wrap_route_with_guard(
        module: Annotated[str, Field(description="Module name.")],
        path: Annotated[str, Field(description="Route path string to find — must match the routesConfig entry exactly.")],
        guard_component: Annotated[str, Field(description="Wrapper component name, e.g. 'KycRequired'.")],
        import_from: Annotated[
            str | None,
            Field(description="Optional import path for the guard component. Default: ../../core/<Guard>."),
        ] = None,
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Wrap a route's `element:` with an additional guard component (e.g. KycRequired, FeatureGate).

        Handles both `withSuspense(Component)` and JSX `<Component />` element styles.
        """
        return cg_guard.wrap_route_with_guard(
            module, path, guard_component, import_from=import_from, apply=apply
        )

    @mcp.tool()
    def add_feature_flag_gate(
        file_path: Annotated[str, Field(description="Repo-relative path of the JSX file.")],
        element_anchor: Annotated[
            str,
            Field(description="Substring uniquely identifying the opening tag, e.g. '<SomeBlock' or 'data-testid=\"foo\"'."),
        ],
        flag_expression: Annotated[
            str,
            Field(description="JS expression that gates rendering, e.g. 'flags.useNewWalletList'."),
        ],
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Wrap a JSX element with `{flag_expression && (...)}`. Refuses if the anchor is ambiguous."""
        return cg_flag.add_feature_flag_gate(file_path, element_anchor, flag_expression, apply=apply)

    @mcp.tool()
    def add_navigation_entry(
        path: Annotated[str, Field(description="URL path, e.g. '/referrals-tracking'.")],
        label: Annotated[str, Field(description="Visible label.")],
        icon_class: Annotated[
            str,
            Field(description="Icon sprite class, e.g. 'wallets-menu' (matches existing patterns in header.jsx)."),
        ],
        apply: Annotated[bool, Field()] = False,
    ) -> dict:
        """Add a MobileNavItem to src/core/layout/header.jsx.

        Scope: mobile nav block only. The desktop sidebar is tenant-themed and not
        handled by this tool — Claude should locate and patch it manually if needed.
        """
        return cg_nav.add_navigation_entry(path, label, icon_class, apply=apply)
