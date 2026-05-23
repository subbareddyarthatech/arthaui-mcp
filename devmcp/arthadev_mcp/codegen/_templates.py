"""String templates for code generation. Conventions captured from the User UI repo:

- `routesConfig.jsx` — ProtectedRoute wrapper, lazy + withSuspense for children, PageError errorElement.
- `httpServices.js` — apisauce client aliased as `appClientMethods`; async/await returning the response.
- `<module>.reducer.js` — Redux Toolkit createSlice with `{ loading, data }` state shape per slot.
- Components — default-exported PascalCase functions; Tailwind classes that reference CSS variables
  via the theme tokens (`text-textPrimary`, etc).
"""

ROUTES_CONFIG_TEMPLATE = """\
import React, {{ lazy }} from "react";
import ProtectedRoute from "../../core/layout/protected.route";
import PageError from "../../core/layout/pageError";
import withSuspense from "../../core/shared/withSuspense.jsx";

const {Module} = lazy(() => import("./index.jsx"));
const {Module}Layout = lazy(() => import("./Layout.jsx"));

const RoutesConfig = [
  {{
    path: "{path}",
    element: (
      <ProtectedRoute>
        <{Module} />
      </ProtectedRoute>
    ),
    children: [
      {{
        index: true,
        element: withSuspense({Module}Layout),
      }},
    ],
    errorElement: <PageError />,
  }},
];

export default RoutesConfig;
"""


MODULE_INDEX_TEMPLATE = """\
import {{ Outlet }} from "react-router-dom";

const {Module} = () => {{
  return (
    <div className="{path}-page">
      <Outlet />
    </div>
  );
}};

export default {Module};
"""


MODULE_LAYOUT_TEMPLATE = """\
const {Module}Layout = () => {{
  return (
    <div className="{path}-layout p-4">
      <h1 className="text-textPrimary text-lg font-semibold">{Module}</h1>
    </div>
  );
}};

export default {Module}Layout;
"""


HTTP_SERVICE_TEMPLATE = """\
import {{ {client} as appClientMethods }} from "../../api/httpClient";

// Endpoints for the `{module}` module — added by arthadev-mcp scaffold.
// Keep one function per backend call; use async/await + return the response.

export const example{Module} = async () => {{
  try {{
    return await appClientMethods.get("{example_path}");
  }} catch (error) {{
    throw error;
  }}
}};
"""


REDUCER_TEMPLATE = """\
import {{ createSlice }} from '@reduxjs/toolkit';

const initialState = {{
  list: {{ loading: false, data: [] }},
}};

const {camel}Slice = createSlice({{
  name: '{camel}',
  initialState,
  reducers: {{
    setList(state, action) {{
      state.list = {{ data: action.payload.data, loading: action.payload.loading }};
    }},
  }},
}});

export const {{ setList }} = {camel}Slice.actions;
export default {camel}Slice.reducer;
"""


COMPONENT_PAGE_TEMPLATE = """\
const {Component} = ({props_destructure}) => {{
  return (
    <div className="p-4">
      <h2 className="text-textPrimary text-md font-semibold">{Component}</h2>
    </div>
  );
}};

export default {Component};
"""


COMPONENT_CARD_TEMPLATE = """\
const {Component} = ({props_destructure}) => {{
  return (
    <div className="rounded-lg border border-cardBorder bg-sectionBG p-4">
      <h3 className="text-textPrimary text-sm font-medium">{Component}</h3>
    </div>
  );
}};

export default {Component};
"""


COMPONENT_FORM_TEMPLATE = """\
import {{ Form, Input, Button }} from "antd";

const {Component} = ({{ onFinish }}) => {{
  const [form] = Form.useForm();
  return (
    <Form form={{form}} layout="vertical" onFinish={{onFinish}} className="space-y-3">
      <Form.Item name="name" label="Name" rules={{[{{ required: true, message: "Required" }}]}}>
        <Input placeholder="Enter name" />
      </Form.Item>
      <Button type="primary" htmlType="submit">Submit</Button>
    </Form>
  );
}};

export default {Component};
"""


def http_service_client_for_url(url: str) -> str:
    """Pick the right apisauce client based on the URL's path prefix."""
    u = url.lower()
    if any(u.startswith(p) for p in ("asset/", "buy", "sell", "exchange")):
        return "exchangeApiClientMethods"
    if u.startswith("payments") or "/payouts" in u or "/payins" in u:
        return "paymentsApiClientMethods"
    if u.startswith("cards") or u.startswith("cardwallet"):
        return "cardsApiClientMethods"
    if u.startswith("banks") or u.startswith("accounts"):
        return "banksApiClientMethods"
    if u.startswith("loyalty") or "rewards" in u:
        return "loyaltyApiClientMethods"
    return "coreApiClientMethods"
