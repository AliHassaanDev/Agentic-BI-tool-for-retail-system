r"""Retail Analytics — Minimalist Agentic BI Workspace.

Run via:
    .venv\Scripts\panel.exe serve app.py --show --port 5006
"""

from __future__ import annotations

import html
import os
import re
import uuid
from pathlib import Path

from dotenv import load_dotenv
import pandas as pd
import panel as pn

from bi_agent import AVAILABLE_MODELS, BIResult, FastBIAgent, build_bokeh_chart

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DUCKDB_PATH = BASE_DIR / "data" / "retail_dw.duckdb"
if not DUCKDB_PATH.exists():
    raise FileNotFoundError(
        f"DuckDB warehouse not found at {DUCKDB_PATH}. "
        "Run `.venv\\Scripts\\python.exe scripts\\generate_dummy_data.py` first."
    )

BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400&display=swap');

:root {
    --bg-canvas: #131314;
    --bg-surface: #1e1f20;
    --bg-elevated: #28292a;
    --bg-hover: #333537;
    --border-hairline: #333537;
    --text-primary: #e3e3e3;
    --text-secondary: #9aa0a6;
    --text-muted: #747775;
    --accent: #a8c7fa;
    --accent-ink: #062e6f;
    --sql-bg: #161718;
    --sql-text: #c2d7fb;
}

html, body {
    background-color: var(--bg-canvas) !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif !important;
    margin: 0;
    height: 100%;
    overflow: hidden !important;
}

.bk-root {
    background-color: transparent !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif !important;
}

.sidebar-shell {
    background-color: var(--bg-surface) !important;
    border-right: 1px solid var(--border-hairline) !important;
    padding: 18px 14px !important;
}

.topbar-shell {
    background-color: var(--bg-canvas) !important;
    border-bottom: 1px solid var(--border-hairline) !important;
    padding: 10px 24px !important;
}

.kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 10px;
    width: 100%;
    box-sizing: border-box;
}

@media (max-width: 1100px) {
    .kpi-grid {
        grid-template-columns: repeat(3, minmax(0, 1fr));
    }
}

.kpi-tile {
    background-color: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: 14px;
    padding: 10px 14px;
    box-sizing: border-box;
}

.kpi-label {
    font-size: 11px;
    font-weight: 500;
    color: var(--text-secondary);
    margin-bottom: 4px;
}

.kpi-value {
    font-size: 17px;
    font-weight: 600;
    color: var(--text-primary);
}

.turn-block {
    background-color: var(--bg-surface) !important;
    border: 1px solid var(--border-hairline) !important;
    border-radius: 18px !important;
    padding: 20px 24px !important;
    box-sizing: border-box !important;
}

.prompt-shell {
    background-color: var(--bg-surface) !important;
    border: 1.5px solid #444746 !important;
    border-radius: 22px !important;
    padding: 12px 16px 10px 16px !important;
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.28) !important;
}

html.light-mode .prompt-shell {
    border-color: #c4c7cc !important;
    box-shadow: 0 6px 24px rgba(31, 35, 40, 0.08) !important;
}

.prompt-shell:focus-within {
    border-color: var(--accent) !important;
    box-shadow: 0 6px 26px rgba(168, 199, 250, 0.14) !important;
}

.sql-details {
    margin-top: 8px;
    border: 1px solid var(--border-hairline);
    border-radius: 12px;
    background-color: var(--sql-bg);
    padding: 8px 14px;
}

.sql-details summary {
    cursor: pointer;
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
    outline: none;
}

.sql-details pre {
    margin: 10px 0 4px 0;
    font-family: 'JetBrains Mono', 'Consolas', monospace;
    font-size: 12px;
    line-height: 1.5;
    color: var(--sql-text);
    overflow-x: auto;
    white-space: pre-wrap;
}

.tabulator {
    background-color: var(--sql-bg) !important;
    border: 1px solid var(--border-hairline) !important;
    border-radius: 12px !important;
    overflow: hidden !important;
}
html.light-mode {
    --bg-canvas: #f3f4f6;
    --bg-surface: #faf9f6;
    --bg-elevated: #eceef1;
    --bg-hover: #e2e5ea;
    --border-hairline: #d5d8de;
    --text-primary: #1f2328;
    --text-secondary: #57606a;
    --text-muted: #6e7781;
    --accent: #1a73e8;
    --accent-ink: #faf9f6;
    --sql-bg: #f0f2f5;
    --sql-text: #174ea6;
}

::view-transition-old(root),
::view-transition-new(root) {
    animation: none;
    mix-blend-mode: normal;
}

::view-transition-old(root) {
    z-index: 1;
}

::view-transition-new(root) {
    z-index: 9999;
}
"""


def _widget_css(theme: str = "dark") -> dict[str, str]:
    """Use CSS custom properties so Shadow DOM widgets switch atomically with :root."""
    return {
        "chat_item": """
            :host .bk-btn, .bk-btn {
                background-color: transparent !important; color: var(--text-secondary) !important; border: none !important;
                border-radius: 10px !important; font-size: 13px !important; font-weight: 400 !important;
                text-align: left !important; justify-content: flex-start !important; padding: 8px 10px !important;
                white-space: nowrap !important; overflow: hidden !important; text-overflow: ellipsis !important;
                width: 100% !important; box-shadow: none !important;
            }
            :host .bk-btn:hover, .bk-btn:hover { background-color: var(--bg-elevated) !important; color: var(--text-primary) !important; }
        """,
        "chat_active": """
            :host .bk-btn, .bk-btn {
                background-color: var(--bg-elevated) !important; color: var(--text-primary) !important; border: none !important;
                border-radius: 10px !important; font-size: 13px !important; font-weight: 500 !important;
                text-align: left !important; justify-content: flex-start !important; padding: 8px 10px !important;
                white-space: nowrap !important; overflow: hidden !important; text-overflow: ellipsis !important;
                width: 100% !important; box-shadow: none !important;
            }
        """,
        "new_chat": """
            :host .bk-btn, .bk-btn {
                background-color: var(--bg-elevated) !important; color: var(--text-primary) !important; border: 1px solid var(--border-hairline) !important;
                border-radius: 20px !important; font-size: 13px !important; font-weight: 500 !important;
                text-align: left !important; justify-content: flex-start !important; padding: 9px 14px !important;
                width: 100% !important; box-shadow: none !important;
            }
            :host .bk-btn:hover, .bk-btn:hover { background-color: var(--bg-hover) !important; }
        """,
        "secondary": """
            :host .bk-btn, .bk-btn {
                background-color: var(--bg-surface) !important; color: var(--text-primary) !important; border: 1px solid var(--border-hairline) !important;
                border-radius: 12px !important; font-size: 12.5px !important; font-weight: 500 !important;
                padding: 6px 12px !important; box-shadow: none !important;
            }
            :host .bk-btn:hover, .bk-btn:hover { background-color: var(--bg-elevated) !important; }
        """,
        "primary": """
            :host .bk-btn, .bk-btn {
                background-color: var(--accent) !important; color: var(--accent-ink) !important; border: none !important;
                border-radius: 20px !important; font-size: 13px !important; font-weight: 600 !important;
                padding: 0 18px !important; box-shadow: none !important;
            }
            :host .bk-btn:hover, .bk-btn:hover { filter: brightness(1.08); }
        """,
        "chip": """
            :host .bk-btn, .bk-btn {
                background-color: var(--bg-surface) !important; color: var(--accent) !important; border: 1px solid var(--border-hairline) !important;
                border-radius: 999px !important; font-size: 12px !important; font-weight: 500 !important;
                padding: 7px 14px !important; box-shadow: none !important;
            }
            :host .bk-btn:hover, .bk-btn:hover { background-color: var(--bg-elevated) !important; border-color: var(--accent) !important; }
        """,
        "input": """
            :host input.bk-input, input.bk-input {
                background-color: transparent !important; color: var(--text-primary) !important; border: none !important;
                box-shadow: none !important; font-size: 15px !important; padding: 8px 2px 10px 2px !important;
            }
            :host input.bk-input::placeholder, input.bk-input::placeholder { color: var(--text-muted) !important; }
        """,
        "select": """
            :host select.bk-input, select.bk-input {
                background-color: var(--bg-elevated) !important; color: var(--text-secondary) !important; border: 1px solid var(--border-hairline) !important;
                border-radius: 999px !important; font-size: 12px !important; font-weight: 500 !important;
                padding: 5px 12px !important; cursor: pointer !important;
            }
            :host select.bk-input:hover, select.bk-input:hover {
                background-color: var(--bg-hover) !important; color: var(--text-primary) !important;
            }
        """,
        "tabulator": """
            :host .tabulator, .tabulator {
                background-color: var(--bg-surface) !important;
                border: 1px solid var(--border-hairline) !important;
                border-radius: 12px !important;
                font-size: 12.5px !important;
                color: var(--text-primary) !important;
                width: 100% !important;
            }
            :host .tabulator-header, .tabulator-header {
                background-color: var(--bg-elevated) !important;
                border-bottom: 1px solid var(--border-hairline) !important;
                color: var(--text-primary) !important;
            }
            :host .tabulator-col, .tabulator-col {
                background-color: var(--bg-elevated) !important;
                border-right: 1px solid var(--border-hairline) !important;
                color: var(--text-primary) !important;
            }
            :host .tabulator-row, .tabulator-row {
                background-color: var(--bg-surface) !important;
                color: var(--text-primary) !important;
                border-bottom: 1px solid var(--border-hairline) !important;
            }
            :host .tabulator-row.tabulator-row-even, .tabulator-row.tabulator-row-even {
                background-color: var(--bg-hover) !important;
            }
            :host .tabulator-footer, .tabulator-footer {
                background-color: var(--bg-elevated) !important;
                border-top: 1px solid var(--border-hairline) !important;
                color: var(--text-secondary) !important;
            }
        """,
    }


pn.extension("tabulator", raw_css=[BASE_CSS])

agent = FastBIAgent(duckdb_path=DUCKDB_PATH)
exec_kpis = agent.get_executive_kpis()

STARTER_PROMPTS = [
    "Last month sales and profit",
    "Monthly net revenue across 2025 and 2026",
    "Products with highest stockout rate",
    "Marketing spend and ROAS by channel",
]


def _format_metric_label(prefix: str, col_name: str) -> str:
    clean = re.sub(r"^(total|avg|sum|mean)_", "", col_name, flags=re.IGNORECASE)
    clean = clean.replace("_", " ").strip().title()
    return f"{prefix} {clean}" if prefix else clean


def render_kpi_grid(kpis: dict[str, str]) -> pn.pane.HTML:
    tiles = "".join(
        f'<div class="kpi-tile"><div class="kpi-label">{html.escape(k)}</div>'
        f'<div class="kpi-value">{html.escape(v)}</div></div>'
        for k, v in kpis.items()
    )
    return pn.pane.HTML(f'<div class="kpi-grid">{tiles}</div>', sizing_mode="stretch_width")


def build_result_card(result: BIResult, theme: str, on_followup) -> pn.Column:
    plan = result.plan
    df = result.df
    css_map = _widget_css(theme)

    meta_text = f"{result.elapsed_s}s · {result.model} · {len(df):,} rows"
    if result.repaired:
        meta_text += " · auto-corrected"

    header_html = pn.pane.HTML(
        f"""
        <div style="border-bottom:1px solid var(--border-hairline); padding-bottom:12px; margin-bottom:14px;">
            <div style="display:flex; justify-content:space-between; align-items:center; gap:12px; margin-bottom:8px;">
                <span style="font-size:13px; font-weight:500; color:var(--accent);">{html.escape(result.question)}</span>
                <span style="font-size:11.5px; color:var(--text-muted); white-space:nowrap;">{html.escape(meta_text)}</span>
            </div>
            <div style="font-size:17px; font-weight:600; color:var(--text-primary); margin-bottom:4px;">
                {html.escape(plan.title)}
            </div>
            <div style="font-size:13.5px; color:var(--text-secondary); line-height:1.5;">
                {html.escape(plan.summary)}
            </div>
        </div>
        """,
        sizing_mode="stretch_width",
    )

    items: list = [header_html]

    if result.error:
        items.append(
            pn.pane.HTML(
                f'<div style="padding:12px 16px; border-radius:12px; background:#2c1b1e; border:1px solid #5c2b31; color:#f28b82; font-size:13px;">'
                f"{html.escape(result.error)}</div>",
                sizing_mode="stretch_width",
            )
        )
    elif not df.empty:
        num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        if num_cols:
            mini_kpis: dict[str, str] = {"Rows": f"{len(df):,}"}
            for col in num_cols[:3]:
                if len(df) == 1:
                    mini_kpis[_format_metric_label("", col)] = f"{df[col].iloc[0]:,.2f}"
                elif any(tok in col.lower() for tok in ("rate", "pct", "score", "roas", "avg")):
                    mini_kpis[_format_metric_label("Avg", col)] = f"{df[col].mean():,.2f}"
                else:
                    mini_kpis[_format_metric_label("Total", col)] = f"{df[col].sum():,.2f}"
            items.append(render_kpi_grid(mini_kpis))

        fig = build_bokeh_chart(result, theme=theme)
        if fig is not None:
            fig.height = 320
            items.append(
                pn.pane.Bokeh(fig, sizing_mode="stretch_width", height=325, margin=(14, 0, 14, 0))
            )

        display_df = df.head(500).copy()
        for col in display_df.select_dtypes(include=["float", "float64"]).columns:
            display_df[col] = display_df[col].round(2)

        table_height = min(340, 62 + len(display_df) * 34)
        table_widget = pn.widgets.Tabulator(
            display_df,
            theme="simple" if theme == "light" else "midnight",
            layout="fit_columns",
            pagination="local",
            page_size=8,
            sizing_mode="stretch_width",
            height=max(150, table_height),
            show_index=False,
            disabled=True,
            stylesheets=[css_map["tabulator"]],
            margin=(4, 0, 10, 0),
        )
        items.append(table_widget)
    else:
        items.append(
            pn.pane.HTML(
                '<div style="padding:12px 16px; border-radius:12px; background:#26231a; border:1px solid #4a4124; color:#fdd663; font-size:13px;">'
                "Query returned 0 rows.</div>",
                sizing_mode="stretch_width",
            )
        )

    items.append(
        pn.pane.HTML(
            f'<details class="sql-details"><summary>SQL query</summary><pre>{html.escape(plan.sql)}</pre></details>',
            sizing_mode="stretch_width",
        )
    )

    if plan.follow_ups:
        chips = []
        for q in plan.follow_ups[:3]:
            btn = pn.widgets.Button(name=q, stylesheets=[css_map["chip"]])
            btn.on_click(lambda _, prompt=q: on_followup(prompt))
            chips.append(btn)
        items.append(
            pn.FlexBox(*chips, flex_wrap="wrap", sizing_mode="stretch_width", margin=(12, 0, 0, 0), styles={"gap": "8px"})
        )

    return pn.Column(
        *items,
        css_classes=["turn-block"],
        sizing_mode="stretch_width",
        margin=(0, 0, 18, 0),
    )


# --- State ---
current_theme: str = "dark"
chats: dict[str, dict] = {}
active_chat_id: str = str(uuid.uuid4())
chats[active_chat_id] = {"title": "New chat", "results": []}

init_css = _widget_css(current_theme)

THEME_TRANSITION_JS = """
const btn = cb_obj;
let x = window.innerWidth - 90;
let y = 24;
try {
    const el = document.querySelector('.theme-toggle-btn') || document.activeElement;
    if (el && el.getBoundingClientRect) {
        const r = el.getBoundingClientRect();
        if (r.width > 0) {
            x = r.left + r.width / 2;
            y = r.top + r.height / 2;
        }
    }
} catch (e) {}

const endRadius = Math.hypot(
    Math.max(x, window.innerWidth - x),
    Math.max(y, window.innerHeight - y)
);

const applyThemeClass = () => {
    document.documentElement.classList.toggle('light-mode');
};

if (!document.startViewTransition) {
    applyThemeClass();
} else {
    const transition = document.startViewTransition(() => {
        applyThemeClass();
    });
    transition.ready.then(() => {
        document.documentElement.animate(
            {
                clipPath: [
                    `circle(0px at ${x}px ${y}px)`,
                    `circle(${endRadius}px at ${x}px ${y}px)`,
                ],
            },
            {
                duration: 500,
                easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
                pseudoElement: '::view-transition-new(root)',
            }
        );
    });
}
"""

theme_btn = pn.widgets.Button(name="Light mode", css_classes=["theme-toggle-btn"], stylesheets=[init_css["secondary"]], width=102)
theme_btn.jscallback(clicks=THEME_TRANSITION_JS)
model_select = pn.widgets.Select(
    name="",
    options=AVAILABLE_MODELS,
    value=os.getenv("LUMEN_GEMINI_MODEL", AVAILABLE_MODELS[0])
    if os.getenv("LUMEN_GEMINI_MODEL") in AVAILABLE_MODELS
    else AVAILABLE_MODELS[0],
    width=190,
    stylesheets=[init_css["select"]],
)
prompt_input = pn.widgets.TextInput(
    placeholder="Ask about sales, inventory, marketing, stores, or support",
    stylesheets=[init_css["input"]],
    sizing_mode="stretch_width",
)
run_button = pn.widgets.Button(name="Run", stylesheets=[init_css["primary"]], width=84, height=36)
new_chat_btn = pn.widgets.Button(name="+  New chat", stylesheets=[init_css["new_chat"]], width=228)
loading_spinner = pn.indicators.LoadingSpinner(value=False, size=20, color="primary", visible=False)

chat_list_col = pn.Column(width=228, styles={"gap": "4px"})


def make_empty_state(theme: str, on_pick) -> pn.Column:
    chip_css = _widget_css(theme)["chip"]
    starter_btns = []
    for q in STARTER_PROMPTS:
        b = pn.widgets.Button(name=q, stylesheets=[chip_css])
        b.on_click(lambda _, prompt=q: on_pick(prompt))
        starter_btns.append(b)
    return pn.Column(
        pn.pane.HTML(
            """
            <div style="text-align:center; padding:36px 20px 18px 20px;">
                <div style="font-size:22px; font-weight:600; color:var(--text-primary); margin-bottom:8px;">
                    Retail Analytics
                </div>
                <div style="font-size:13.5px; color:var(--text-secondary); max-width:520px; margin:0 auto; line-height:1.55;">
                    Ask a question about sales, inventory, marketing, or support.
                    Each response includes summary metrics, a chart, and tabular data.
                </div>
            </div>
            """,
            sizing_mode="stretch_width",
        ),
        pn.FlexBox(
            *starter_btns,
            flex_wrap="wrap",
            justify_content="center",
            sizing_mode="stretch_width",
            styles={"gap": "8px", "padding": "0 20px 24px 20px"},
        ),
        sizing_mode="stretch_width",
        styles={"border": "1px solid var(--border-hairline)", "border-radius": "18px", "background": "var(--bg-surface)"},
    )


feed_column = pn.Column(
    sizing_mode="stretch_both",
    scroll=True,
    styles={"padding-right": "6px"},
)


def refresh_sidebar() -> None:
    css_map = _widget_css(current_theme)
    btns = []
    for cid, cdata in reversed(list(chats.items())):
        style = css_map["chat_active"] if cid == active_chat_id else css_map["chat_item"]
        btn = pn.widgets.Button(name=cdata["title"], stylesheets=[style], width=228)
        btn.on_click(lambda _, target_id=cid: switch_chat(target_id))
        btns.append(btn)
    chat_list_col.objects = btns


def render_active_chat() -> None:
    results = chats[active_chat_id]["results"]
    if not results:
        feed_column.objects = [make_empty_state(current_theme, execute_query)]
    else:
        feed_column.objects = [
            build_result_card(res, current_theme, on_followup=execute_query)
            for res in results
        ]


def switch_chat(target_id: str) -> None:
    global active_chat_id
    if target_id in chats:
        active_chat_id = target_id
        refresh_sidebar()
        render_active_chat()


def create_new_chat(_=None) -> None:
    global active_chat_id
    if not chats[active_chat_id]["results"]:
        return
    new_id = str(uuid.uuid4())
    chats[new_id] = {"title": "New chat", "results": []}
    active_chat_id = new_id
    refresh_sidebar()
    render_active_chat()


def toggle_theme(_=None) -> None:
    global current_theme
    current_theme = "light" if current_theme == "dark" else "dark"
    theme_btn.name = "Dark mode" if current_theme == "light" else "Light mode"
    if chats[active_chat_id]["results"]:
        render_active_chat()


def execute_query(question_text: str) -> None:
    q = (question_text or "").strip()
    if not q:
        return

    loading_spinner.visible = True
    loading_spinner.value = True
    run_button.disabled = True
    prompt_input.value = ""
    prompt_input.value_input = ""
    latest_prompt["text"] = ""

    try:
        result = agent.ask(question=q, model=model_select.value, temperature=0.1)
        chat = chats[active_chat_id]
        if not chat["results"]:
            chat["title"] = q[:34] + ("..." if len(q) > 34 else "")
        chat["results"].append(result)

        refresh_sidebar()
        render_active_chat()
    finally:
        loading_spinner.value = False
        loading_spinner.visible = False
        run_button.disabled = False


latest_prompt = {"text": ""}
prompt_input.param.watch(lambda ev: latest_prompt.__setitem__("text", ev.new or ""), "value_input")
run_button.on_click(lambda _: execute_query(prompt_input.value or prompt_input.value_input or latest_prompt["text"]))
prompt_input.param.watch(lambda _: execute_query(prompt_input.value or prompt_input.value_input or latest_prompt["text"]), "enter_pressed")
new_chat_btn.on_click(create_new_chat)
theme_btn.on_click(toggle_theme)

refresh_sidebar()
render_active_chat()

sidebar = pn.Column(
    pn.pane.HTML(
        '<div style="font-size:15px; font-weight:600; color:var(--text-primary); margin-bottom:14px; padding-left:4px;">Retail Analytics</div>'
    ),
    new_chat_btn,
    pn.pane.HTML(
        '<div style="font-size:11px; font-weight:600; color:var(--text-muted); margin:20px 0 8px 6px; text-transform:uppercase; letter-spacing:0.05em;">Recent</div>'
    ),
    pn.Column(chat_list_col, sizing_mode="stretch_both", scroll=True),
    width=256,
    css_classes=["sidebar-shell"],
    sizing_mode="stretch_height",
)

topbar = pn.Row(
    pn.pane.HTML('<div style="font-size:14px; font-weight:500; color:var(--text-primary);">Overview</div>', sizing_mode="stretch_width", align="center"),
    theme_btn,
    sizing_mode="stretch_width",
    css_classes=["topbar-shell"],
    align="center",
)

prompt_footer = pn.Row(
    model_select,
    pn.Spacer(sizing_mode="stretch_width"),
    loading_spinner,
    run_button,
    sizing_mode="stretch_width",
    align="center",
    margin=(4, 0, 0, 0),
)

prompt_bar = pn.Column(
    prompt_input,
    prompt_footer,
    sizing_mode="stretch_width",
    css_classes=["prompt-shell"],
)

workspace_body = pn.Column(
    render_kpi_grid(exec_kpis),
    feed_column,
    prompt_bar,
    sizing_mode="stretch_both",
    styles={"padding": "16px 24px 20px 24px", "gap": "14px", "overflow": "hidden"},
)

main_col = pn.Column(
    topbar,
    workspace_body,
    sizing_mode="stretch_both",
    styles={"overflow": "hidden"},
)

app_layout = pn.Row(
    sidebar,
    main_col,
    sizing_mode="stretch_both",
    styles={"height": "100vh", "overflow": "hidden"},
)
app_layout.servable(title="Retail Analytics")
