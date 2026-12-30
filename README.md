# Retail DWBI — HoloViz Lumen AI Integration

An open-source **Agentic BI** integration using **HoloViz Lumen (`lumen[ai-google]`)**, **Google Gemini**, and **DuckDB** on a synthetic **Retail E-Commerce Star Schema** warehouse.

## Project Structure

- `scripts/generate_dummy_data.py` — Generates deterministic dummy retail star-schema data (`data/retail_dw.duckdb`, `data/retail_dw.db`, and `data/csv/*.csv`).
- `app.py` — Configures `DuckDBSource`, `lumen.ai.llm.Google`, and `lumen.ai.ExplorerUI`.
- `run.ps1` — PowerShell helper to generate data (if missing) and launch the Lumen AI server.
- `.env.example` — Environment template for `GEMINI_API_KEY` and optional `LUMEN_GEMINI_MODEL`.

## Star Schema (`data/retail_dw.duckdb`)

| Table / View | Type | Rows | Description |
| --- | --- | --- | --- |
| `fact_sales` | Fact | 2,500 | Order lines with `quantity`, `unit_price`, `discount_pct`, `gross_amount`, `net_revenue`, `total_cost`, `profit`, `order_status` |
| `dim_date` | Dimension | 731 | Calendar dates (2024–2025) with `year`, `quarter`, `month`, `month_name`, `day_of_week`, `is_weekend` |
| `dim_customers` | Dimension | 200 | Customers with `segment` (`Consumer`, `Corporate`, `VIP`), `country`, `region`, `city` |
| `dim_products` | Dimension | 18 | Product catalog across `Electronics`, `Home & Kitchen`, `Apparel`, `Office Supplies`, `Sports` |
| `dim_stores` | Dimension | 8 | Storefronts (`Online`, `Flagship`, `Mall Retail`) across North America, Europe, and Asia Pacific |
| `vw_sales_enriched` | View | 2,500 | Pre-joined analytical view combining `fact_sales` with all 4 dimension tables |

## Quickstart

1. **Configure your Gemini API key:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` and set `GEMINI_API_KEY` (get one from [Google AI Studio](https://aistudio.google.com/apikey)).

2. **Launch the Agentic BI UI:**
   ```powershell
   .\run.ps1
   ```
   Or directly via Panel:
   ```powershell
   .venv\Scripts\panel.exe serve app.py --show --port 5006
   ```

   *(Alternative CLI mode on CSVs without `app.py`)*:
   ```powershell
   .venv\Scripts\lumen-ai.exe serve data\csv\fact_sales.csv data\csv\dim_products.csv data\csv\dim_customers.csv data\csv\dim_stores.csv data\csv\dim_date.csv --provider google --show
   ```

## Sample Questions to Ask Lumen AI

- *"What is the total net revenue and profit by product category in 2025? Plot a bar chart."*
- *"Show the monthly net revenue trend across 2024 and 2025 as a line chart."*
- *"Which customer segment has the highest average order value and profit margin?"*
- *"Compare total sales across store types (Online vs Flagship vs Mall Retail) by region."*
- *"Top 5 best-selling products by profit, excluding returned orders."*
