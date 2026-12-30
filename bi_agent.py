"""Fast HoloViz Lumen + Google Gemini Agentic BI Engine.

Uses:
- lumen.sources.duckdb.DuckDBSource for the enterprise retail star-schema warehouse
- google-genai structured JSON output for single-shot NL-to-SQL + BI chart planning
- Automatic 1-step SQL self-correction if DuckDB raises an execution error
- Native Bokeh dark-theme interactive chart builder
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import duckdb
import pandas as pd
from bokeh.models import ColumnDataSource, HoverTool, NumeralTickFormatter
from bokeh.palettes import Category10
from bokeh.plotting import figure
from bokeh.transform import cumsum
from google import genai
from google.genai import types
from lumen.sources.duckdb import DuckDBSource
from pydantic import BaseModel, Field

GEMINI_PALETTE = [
    "#8ab4f8",  # Google Blue
    "#c58af9",  # Gemini Violet
    "#81c995",  # Google Green
    "#fdd663",  # Google Yellow
    "#f28b82",  # Google Red
    "#78d9ec",  # Cyan
    "#fcad70",  # Orange
    "#d7aefb",  # Lavender
]

AVAILABLE_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-2.5-pro",
]


class BIPlan(BaseModel):
    """Structured BI query & visualization plan returned by Gemini."""

    title: str = Field(description="Concise executive title for the chart/result.")
    summary: str = Field(
        description="1-2 sentence analytical takeaway explaining what to look for in the result."
    )
    sql: str = Field(
        description="Valid read-only DuckDB SELECT query using the provided tables/views."
    )
    chart_type: Literal["bar", "line", "area", "scatter", "pie", "table", "kpi"] = Field(
        description="Best visualization type for the returned columns."
    )
    x: str | None = Field(
        default=None,
        description="Exact column name from the SQL output for the X-axis / category / label.",
    )
    y: list[str] = Field(
        default_factory=list,
        description="One or more exact numeric column names from the SQL output for the Y-axis / values.",
    )
    color: str | None = Field(
        default=None,
        description="Optional categorical column name for series grouping.",
    )
    follow_ups: list[str] = Field(
        default_factory=list,
        description="2-3 concise follow-up BI questions the user could ask next.",
    )


@dataclass
class BIResult:
    """Result bundle returned by FastBIAgent.ask()."""

    question: str
    plan: BIPlan
    df: pd.DataFrame
    elapsed_s: float
    model: str
    repaired: bool = False
    error: str | None = None


class FastBIAgent:
    """Single-shot + self-repair Agentic BI orchestrator backed by Lumen DuckDBSource."""

    def __init__(self, duckdb_path: Path, api_key: str | None = None) -> None:
        self.duckdb_path = Path(duckdb_path)
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

        tables_map = {
            "fact_sales": "SELECT * FROM fact_sales",
            "fact_inventory": "SELECT * FROM fact_inventory",
            "fact_marketing_campaigns": "SELECT * FROM fact_marketing_campaigns",
            "fact_customer_support": "SELECT * FROM fact_customer_support",
            "dim_date": "SELECT * FROM dim_date",
            "dim_customers": "SELECT * FROM dim_customers",
            "dim_products": "SELECT * FROM dim_products",
            "dim_stores": "SELECT * FROM dim_stores",
            "dim_suppliers": "SELECT * FROM dim_suppliers",
            "vw_sales_enriched": "SELECT * FROM vw_sales_enriched",
            "vw_inventory_health": "SELECT * FROM vw_inventory_health",
            "vw_marketing_roi": "SELECT * FROM vw_marketing_roi",
            "vw_support_experience": "SELECT * FROM vw_support_experience",
        }
        self.lumen_source = DuckDBSource(
            uri=str(self.duckdb_path),
            tables=tables_map,
        )
        self.schema_context = self._build_schema_context()
        self._client = genai.Client(api_key=self.api_key) if self.api_key else None

    def _connect(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(str(self.duckdb_path), read_only=True)

    def _build_schema_context(self) -> str:
        """Cache compact schema + row counts + date range once at startup."""
        lines = [
            f"Current reference date: {dt.date(2026, 12, 30).isoformat()} (data spans 2025-01-01 to 2026-12-30).",
            "DuckDB Tables & Pre-Joined Analytical Views:",
        ]
        with self._connect() as con:
            objs = con.execute(
                "SELECT table_name, table_type FROM information_schema.tables "
                "WHERE table_schema='main' ORDER BY table_type, table_name"
            ).fetchall()
            for name, ttype in objs:
                cols = con.execute(f"DESCRIBE {name}").fetchall()
                col_desc = ", ".join(f"{c[0]} ({c[1]})" for c in cols)
                cnt = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
                lines.append(f"- {name} [{ttype}, {cnt} rows]: {col_desc}")
        return "\n".join(lines)

    def get_schema_summary(self) -> list[dict[str, Any]]:
        """Return structured table/view metadata for the UI Schema Explorer."""
        items: list[dict[str, Any]] = []
        with self._connect() as con:
            objs = con.execute(
                "SELECT table_name, table_type FROM information_schema.tables "
                "WHERE table_schema='main' ORDER BY table_type, table_name"
            ).fetchall()
            for name, ttype in objs:
                cnt = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
                cols = [c[0] for c in con.execute(f"DESCRIBE {name}").fetchall()]
                items.append(
                    {
                        "name": name,
                        "type": "View" if "VIEW" in ttype.upper() else "Table",
                        "rows": cnt,
                        "columns": cols,
                    }
                )
        return items

    def get_executive_kpis(self) -> dict[str, str]:
        """Compute instant executive KPIs directly from DuckDB (<15ms, no LLM)."""
        with self._connect() as con:
            sales = con.execute(
                """
                SELECT
                    ROUND(SUM(net_revenue), 0),
                    ROUND(SUM(profit), 0),
                    ROUND(100.0 * SUM(profit) / NULLIF(SUM(net_revenue), 0), 1),
                    COUNT(DISTINCT order_id)
                FROM fact_sales
                WHERE order_status != 'Returned'
                """
            ).fetchone()
            inv = con.execute(
                """
                SELECT ROUND(100.0 * AVG(stockout_flag), 1)
                FROM fact_inventory
                WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM fact_inventory)
                """
            ).fetchone()
            mkt = con.execute(
                "SELECT ROUND(SUM(attributed_revenue_usd) / NULLIF(SUM(spend_usd), 0), 2) FROM fact_marketing_campaigns"
            ).fetchone()
            sup = con.execute(
                "SELECT ROUND(AVG(csat_score), 2) FROM fact_customer_support"
            ).fetchone()

        return {
            "Net Revenue": f"${sales[0]:,.0f}",
            "Gross Margin": f"{sales[2]}%",
            "Total Orders": f"{sales[3]:,}",
            "Stockout Rate": f"{inv[0]}%",
            "Marketing ROAS": f"{mkt[0]}x",
            "Avg CSAT": f"{sup[0]} / 5.0",
        }

    def run_sql(self, sql: str) -> pd.DataFrame:
        """Execute a read-only SQL query via DuckDB and return a DataFrame."""
        with self._connect() as con:
            return con.execute(sql).fetchdf()

    def _call_gemini(
        self, prompt: str, model: str, temperature: float = 0.1
    ) -> BIPlan:
        if not self._client:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured. Add it to .env and restart."
            )
        resp = self._client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=temperature,
                response_mime_type="application/json",
                response_schema=BIPlan,
            ),
        )
        data = json.loads(resp.text)
        return BIPlan.model_validate(data)

    def ask(
        self,
        question: str,
        model: str = "gemini-3.5-flash-lite",
        temperature: float = 0.1,
    ) -> BIResult:
        t0 = time.perf_counter()
        system_prompt = (
            "You are an expert Retail Enterprise BI Analyst using DuckDB.\n"
            "Given the user's question and the schema below, produce ONE clean read-only DuckDB SELECT query "
            "and a visualization plan.\n"
            "Rules:\n"
            "1. Prefer the pre-joined views (`vw_sales_enriched`, `vw_inventory_health`, `vw_marketing_roi`, "
            "`vw_support_experience`) when convenient, or join fact/dim tables directly.\n"
            "2. Always order time series chronologically (e.g. `ORDER BY year, month` or `ORDER BY order_date`) "
            "and aggregate rankings with `ORDER BY ... DESC LIMIT 20`.\n"
            "3. For 'last month' relative to 2026-12-30, use November 2026 (year=2026 AND month=11); "
            "for 'this month' use December 2026; for 'this year' use 2026.\n"
            "4. Never use CREATE, INSERT, UPDATE, or DELETE.\n"
            "5. Ensure `x` and `y` match exact column aliases in your SELECT list.\n"
            "6. Choose `chart_type` thoughtfully: 'line' or 'area' for time trends, 'bar' for category/region comparisons, "
            "'pie' for share-of-total (<= 8 slices), 'scatter' for 2-metric correlation, 'kpi' for single-row totals, "
            "'table' for detailed lists.\n\n"
            f"{self.schema_context}\n\n"
            f"User Question: {question}"
        )

        repaired = False
        try:
            plan = self._call_gemini(system_prompt, model=model, temperature=temperature)
            try:
                df = self.run_sql(plan.sql)
            except Exception as sql_err:
                repaired = True
                repair_prompt = (
                    f"{system_prompt}\n\n"
                    f"Your previous SQL failed:\n```sql\n{plan.sql}\n```\n"
                    f"DuckDB Error: {sql_err}\n"
                    "Fix the SQL and ensure column names in `x` and `y` match the SELECT output."
                )
                plan = self._call_gemini(repair_prompt, model=model, temperature=0.0)
                df = self.run_sql(plan.sql)

            elapsed = round(time.perf_counter() - t0, 2)
            return BIResult(
                question=question,
                plan=plan,
                df=df,
                elapsed_s=elapsed,
                model=model,
                repaired=repaired,
            )
        except Exception as exc:
            elapsed = round(time.perf_counter() - t0, 2)
            fallback_plan = BIPlan(
                title="Query Error",
                summary=f"Could not complete query: {exc}",
                sql="-- No SQL executed",
                chart_type="table",
                follow_ups=[],
            )
            return BIResult(
                question=question,
                plan=fallback_plan,
                df=pd.DataFrame(),
                elapsed_s=elapsed,
                model=model,
                repaired=repaired,
                error=str(exc),
            )


def _style_bokeh_figure(p: figure, theme: str = "dark") -> figure:
    """Apply dark or off-white light studio styling to a Bokeh figure."""
    is_light = theme == "light"
    bg = "#faf9f6" if is_light else "#1e1f20"
    border = "#d5d8de" if is_light else "#333537"
    title_col = "#1f1f1f" if is_light else "#e3e3e3"
    axis_col = "#d5d8de" if is_light else "#343946"
    tick_col = "#5f6368" if is_light else "#9aa0a6"
    label_col = "#444746" if is_light else "#c4c7c5"
    grid_col = "#eceef1" if is_light else "#2a2c2e"
    leg_bg = "#f3f4f6" if is_light else "#28292a"

    p.background_fill_color = bg
    p.border_fill_color = bg
    p.outline_line_color = border
    p.title.text_color = title_col
    p.title.text_font_size = "14px"
    p.title.text_font = "Inter, Segoe UI, sans-serif"

    p.xaxis.axis_line_color = axis_col
    p.yaxis.axis_line_color = axis_col
    p.xaxis.major_tick_line_color = axis_col
    p.yaxis.major_tick_line_color = axis_col
    p.xaxis.minor_tick_line_color = None
    p.yaxis.minor_tick_line_color = None
    p.xaxis.major_label_text_color = tick_col
    p.yaxis.major_label_text_color = tick_col
    p.xaxis.axis_label_text_color = label_col
    p.yaxis.axis_label_text_color = label_col
    p.xgrid.grid_line_color = grid_col
    p.ygrid.grid_line_color = grid_col
    p.grid.grid_line_dash = [4, 4]
    if p.legend:
        p.legend.background_fill_color = leg_bg
        p.legend.background_fill_alpha = 0.9
        p.legend.border_line_color = border
        p.legend.label_text_color = title_col
        p.legend.click_policy = "hide"
    return p


def build_bokeh_chart(result: BIResult, theme: str = "dark") -> figure | None:
    """Render an interactive Bokeh chart from a BIResult."""
    df = result.df.copy()
    plan = result.plan
    if df.empty or plan.chart_type in ("table", "kpi"):
        return None

    # Infer x and y if omitted or mismatched
    cols = list(df.columns)
    num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
    non_num_cols = [c for c in cols if c not in num_cols]

    x_col = plan.x if plan.x in cols else (non_num_cols[0] if non_num_cols else cols[0])
    y_cols = [c for c in plan.y if c in cols and c != x_col]
    if not y_cols:
        y_cols = [c for c in num_cols if c != x_col][:2]
    if not y_cols:
        return None

    chart_type = plan.chart_type

    # Handle Pie / Donut chart
    if chart_type == "pie" and len(df) <= 12:
        y_col = y_cols[0]
        pie_df = df[[x_col, y_col]].copy()
        pie_df[x_col] = pie_df[x_col].astype(str)
        pie_df[y_col] = pd.to_numeric(pie_df[y_col], errors="coerce").fillna(0).clip(lower=0)
        total = pie_df[y_col].sum()
        if total <= 0:
            return None
        pie_df["angle"] = pie_df[y_col] / total * 2 * math.pi
        pie_df["pct"] = (pie_df[y_col] / total * 100).round(1)
        pie_df["color"] = [GEMINI_PALETTE[i % len(GEMINI_PALETTE)] for i in range(len(pie_df))]
        src = ColumnDataSource(pie_df)
        p = figure(
            height=340,
            sizing_mode="stretch_width",
            title=plan.title,
            toolbar_location="right",
            tools="hover,save,reset",
            tooltips=[(x_col, f"@{x_col}"), (y_col, f"@{y_col}{{0,0.00}}"), ("Share", "@pct%")],
            x_range=(-0.6, 1.1),
        )
        p.annular_wedge(
            x=0,
            y=1,
            inner_radius=0.22,
            outer_radius=0.42,
            start_angle=cumsum("angle", include_zero=True),
            end_angle=cumsum("angle"),
            line_color="#16181d",
            line_width=2,
            fill_color="color",
            legend_field=x_col,
            source=src,
        )
        p.axis.visible = False
        p.grid.grid_line_color = None
        return _style_bokeh_figure(p, theme=theme)

    # Convert x to string for categorical bars, or keep datetime/numeric for line/area/scatter
    is_datetime_x = pd.api.types.is_datetime64_any_dtype(df[x_col])
    if not is_datetime_x and df[x_col].dtype == object:
        # Try parsing ISO date strings for line/area charts
        if chart_type in ("line", "area"):
            parsed = pd.to_datetime(df[x_col], errors="coerce")
            if parsed.notna().all():
                df[x_col] = parsed
                is_datetime_x = True

    is_categorical_x = not (is_datetime_x or pd.api.types.is_numeric_dtype(df[x_col]))
    if is_categorical_x or chart_type == "bar":
        df[x_col] = df[x_col].astype(str)
        x_range = list(dict.fromkeys(df[x_col].tolist()))
        p = figure(
            x_range=x_range,
            height=340,
            sizing_mode="stretch_width",
            title=plan.title,
            x_axis_label=x_col,
            y_axis_label=", ".join(y_cols),
            toolbar_location="right",
            tools="pan,box_zoom,reset,save",
        )
        if len(x_range) > 6:
            p.xaxis.major_label_orientation = 0.65
    else:
        x_type = "datetime" if is_datetime_x else "linear"
        p = figure(
            x_axis_type=x_type,
            height=340,
            sizing_mode="stretch_width",
            title=plan.title,
            x_axis_label=x_col,
            y_axis_label=", ".join(y_cols),
            toolbar_location="right",
            tools="pan,box_zoom,wheel_zoom,reset,save",
        )

    src = ColumnDataSource(df)

    if chart_type == "scatter" and len(y_cols) >= 1:
        r = p.scatter(
            x=x_col,
            y=y_cols[0],
            source=src,
            size=9,
            alpha=0.85,
            color=GEMINI_PALETTE[0],
            legend_label=y_cols[0],
        )
        p.add_tools(HoverTool(renderers=[r], tooltips=[(x_col, f"@{x_col}"), (y_cols[0], f"@{y_cols[0]}{{0,0.00}}")]))
    elif chart_type in ("line", "area"):
        for idx, y_col in enumerate(y_cols):
            col_color = GEMINI_PALETTE[idx % len(GEMINI_PALETTE)]
            if chart_type == "area":
                p.varea(x=x_col, y1=0, y2=y_col, source=src, fill_color=col_color, fill_alpha=0.22)
            line_r = p.line(x=x_col, y=y_col, source=src, line_width=2.5, color=col_color, legend_label=y_col)
            dot_r = p.scatter(x=x_col, y=y_col, source=src, size=6, color=col_color)
            fmt = f"@{x_col}{{%F}}" if is_datetime_x else f"@{x_col}"
            p.add_tools(
                HoverTool(
                    renderers=[line_r, dot_r],
                    tooltips=[(x_col, fmt), (y_col, f"@{y_col}{{0,0.00}}")],
                    formatters={f"@{x_col}": "datetime"} if is_datetime_x else {},
                )
            )
    else:
        # Bar chart (single or multi-metric side-by-side via dodge/width)
        n_y = len(y_cols)
        bar_width = 0.72 / max(1, n_y)
        for idx, y_col in enumerate(y_cols):
            col_color = GEMINI_PALETTE[idx % len(GEMINI_PALETTE)]
            if n_y == 1:
                r = p.vbar(
                    x=x_col,
                    top=y_col,
                    width=0.62,
                    source=src,
                    color=col_color,
                    alpha=0.92,
                    legend_label=y_col,
                )
            else:
                from bokeh.transform import dodge

                offset = (idx - (n_y - 1) / 2.0) * (bar_width + 0.03)
                r = p.vbar(
                    x=dodge(x_col, offset, range=p.x_range),
                    top=y_col,
                    width=bar_width,
                    source=src,
                    color=col_color,
                    alpha=0.92,
                    legend_label=y_col,
                )
            p.add_tools(
                HoverTool(
                    renderers=[r],
                    tooltips=[(x_col, f"@{x_col}"), (y_col, f"@{y_col}{{0,0.00}}")],
                )
            )

    p.yaxis.formatter = NumeralTickFormatter(format="0,0.[00]")
    return _style_bokeh_figure(p, theme=theme)
