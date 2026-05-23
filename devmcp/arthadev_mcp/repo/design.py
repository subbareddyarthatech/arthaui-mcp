"""Design-system tokens.

Surfaces:
- Tailwind theme colors/fonts/radii from tailwind.config.js
- CSS variables from `src/themes/*.css` (per-tenant) + `src/index.css` + `src/input.css` + `src/assets/css/styles.css`
- Icon sprite class names from `src/index.css` (`.icon.<name>` selectors with their `background-position`)
- Gradient class names from `src/index.css` + theme files
- Tenant themes available
"""

import re
from pathlib import Path

from . import _fs


COLOR_BLOCK_RE = re.compile(r"colors\s*:\s*\{([^}]*?)\}\s*,", re.DOTALL)
FONT_BLOCK_RE = re.compile(r"fontFamily\s*:\s*\{([^}]*?)\}\s*,", re.DOTALL)
RADIUS_BLOCK_RE = re.compile(r"borderRadius\s*:\s*\{([^}]*?)\}\s*,", re.DOTALL)
KEY_VALUE_RE = re.compile(r"""['"]?([a-zA-Z0-9_\-]+)['"]?\s*:\s*['"]([^'"]+)['"]""")
CSS_VAR_RE = re.compile(r"--([a-zA-Z0-9_\-]+)\s*:\s*([^;]+);")
ICON_CLASS_RE = re.compile(r"\.icon\.([a-zA-Z0-9_-]+)\s*\{([^}]*)\}", re.DOTALL)
BG_POS_RE = re.compile(r"background-position\s*:\s*([^;]+);")


def get_design_system(
    *,
    icon_limit: int = 200,
    css_var_sample: int = 60,
) -> dict:
    root = _fs.repo_root()

    # Tailwind config.
    tw = root / "tailwind.config.js"
    tailwind_colors: dict[str, str] = {}
    tailwind_fonts: dict[str, str] = {}
    tailwind_radii: dict[str, str] = {}
    if tw.exists():
        text = _fs.read_text(tw, max_bytes=512 * 1024)
        cm = COLOR_BLOCK_RE.search(text)
        if cm:
            for k, v in KEY_VALUE_RE.findall(cm.group(1)):
                tailwind_colors[k] = v
        fm = FONT_BLOCK_RE.search(text)
        if fm:
            for k, v in KEY_VALUE_RE.findall(fm.group(1)):
                tailwind_fonts[k] = v
        rm = RADIUS_BLOCK_RE.search(text)
        if rm:
            for k, v in KEY_VALUE_RE.findall(rm.group(1)):
                tailwind_radii[k] = v

    # CSS variables — search the *real* source files.
    css_var_files = [
        root / "src" / "index.css",
        root / "src" / "input.css",
        root / "src" / "assets" / "css" / "styles.css",
    ]
    css_variables: dict[str, str] = {}
    for f in css_var_files:
        if f.exists():
            text = _fs.read_text(f, max_bytes=2 * 1024 * 1024)  # 2 MB safety
            for m in CSS_VAR_RE.finditer(text):
                css_variables.setdefault(m.group(1), m.group(2).strip())

    # Tenant themes — each file is one tenant's overrides.
    themes_dir = root / "src" / "themes"
    tenant_themes: list[dict] = []
    if themes_dir.exists():
        for f in sorted(themes_dir.glob("*.css")):
            text = _fs.read_text(f, max_bytes=2 * 1024 * 1024)
            vars_in_theme = {m.group(1): m.group(2).strip() for m in CSS_VAR_RE.finditer(text)}
            tenant_themes.append(
                {
                    "tenant": f.stem,
                    "file": _fs.rel(f),
                    "variables_count": len(vars_in_theme),
                    "sample_variables": dict(list(vars_in_theme.items())[:20]),
                }
            )

    # Icon sprite classes from src/index.css.
    icon_classes: list[dict] = []
    index_css = root / "src" / "index.css"
    if index_css.exists():
        text = _fs.read_text(index_css, max_bytes=2 * 1024 * 1024)
        for m in ICON_CLASS_RE.finditer(text):
            name = m.group(1)
            body = m.group(2)
            pos_m = BG_POS_RE.search(body)
            icon_classes.append(
                {
                    "class": f"icon {name}",
                    "background_position": (pos_m.group(1).strip() if pos_m else None),
                }
            )
            if len(icon_classes) >= icon_limit:
                break

    # Gradients — both Tailwind `xxxGradient` token references and `.xxxGradient { ... }` classes.
    gradient_tokens = {k: v for k, v in tailwind_colors.items() if "gradient" in k.lower() or "Gradient" in k}

    return {
        "tailwind_config": _fs.rel(tw) if tw.exists() else None,
        "tailwind_colors_count": len(tailwind_colors),
        "tailwind_fonts": tailwind_fonts,
        "tailwind_radii": tailwind_radii,
        "css_variables_count": len(css_variables),
        "css_variables_sample": dict(list(css_variables.items())[:css_var_sample]),
        "tenant_themes_count": len(tenant_themes),
        "tenant_themes": tenant_themes,
        "icon_classes_count": len(icon_classes),
        "icon_classes_sample": icon_classes[:50],
        "gradient_tokens": gradient_tokens,
    }
