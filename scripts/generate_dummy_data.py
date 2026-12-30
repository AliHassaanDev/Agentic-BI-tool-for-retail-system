"""Generate a comprehensive Enterprise Retail Star Schema dataset for Multi-Domain DWBI.

Domains covered:
1. Sales & Revenue BI      -> fact_sales
2. Inventory & Supply BI   -> fact_inventory, dim_suppliers
3. Marketing & ROAS BI     -> fact_marketing_campaigns
4. Customer Support BI     -> fact_customer_support
5. Core Dimensions         -> dim_date, dim_customers, dim_products, dim_stores
6. Pre-joined Views        -> vw_sales_enriched, vw_inventory_health, vw_marketing_roi, vw_support_experience

Outputs:
- CSV files in data/csv/
- SQLite database at data/retail_dw.db
- DuckDB database at data/retail_dw.duckdb
"""

from __future__ import annotations

import csv
import datetime as dt
import random
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CSV_DIR = DATA_DIR / "csv"
SQLITE_PATH = DATA_DIR / "retail_dw.db"
DUCKDB_PATH = DATA_DIR / "retail_dw.duckdb"

SEED = 42
START_DATE = dt.date(2025, 1, 1)
END_DATE = dt.date(2026, 12, 30)
NUM_CUSTOMERS = 250
NUM_ORDERS = 3000
NUM_TICKETS = 600


def build_dim_date(start: dt.date, end: dt.date) -> list[dict]:
    rows = []
    cur = start
    while cur <= end:
        rows.append(
            {
                "date_key": int(cur.strftime("%Y%m%d")),
                "full_date": cur.isoformat(),
                "year": cur.year,
                "quarter": f"Q{(cur.month - 1) // 3 + 1}",
                "month": cur.month,
                "month_name": cur.strftime("%B"),
                "day_of_week": cur.strftime("%A"),
                "is_weekend": 1 if cur.weekday() >= 5 else 0,
            }
        )
        cur += dt.timedelta(days=1)
    return rows


def build_dim_suppliers() -> list[dict]:
    suppliers = [
        ("SUP-01", "Apex ElectroTech Ltd", "Taiwan", 14, 0.96),
        ("SUP-02", "Nordic HomeGoods GmbH", "Germany", 18, 0.94),
        ("SUP-03", "Pacific Apparel Co", "Vietnam", 21, 0.91),
        ("SUP-04", "ErgoWork Manufacturing", "USA", 7, 0.98),
        ("SUP-05", "Summit Athletics Supply", "South Korea", 16, 0.93),
        ("SUP-06", "GlobalRoast Appliances", "Italy", 19, 0.95),
    ]
    return [
        {
            "supplier_id": s[0],
            "supplier_name": s[1],
            "country": s[2],
            "lead_time_days": s[3],
            "reliability_score": s[4],
        }
        for s in suppliers
    ]


def build_dim_stores() -> list[dict]:
    stores = [
        ("ST-001", "Online Storefront (Global)", "Online", "North America", "Seattle", "Maya Lin", 0, 24, 0.0),
        ("ST-002", "Downtown Flagship NYC", "Flagship", "North America", "New York", "Carlos Mendez", 18500, 42, 32000.0),
        ("ST-003", "Chicago Loop Outlet", "Mall Retail", "North America", "Chicago", "Hannah Brooks", 9200, 19, 14500.0),
        ("ST-004", "London Oxford Hub", "Flagship", "Europe", "London", "Oliver Grant", 15000, 35, 28500.0),
        ("ST-005", "Berlin Mitte Store", "Mall Retail", "Europe", "Berlin", "Lena Weber", 8400, 16, 12800.0),
        ("ST-006", "Singapore Marina Bay", "Flagship", "Asia Pacific", "Singapore", "Wei Chen", 14200, 31, 26000.0),
        ("ST-007", "Tokyo Shibuya Concept", "Mall Retail", "Asia Pacific", "Tokyo", "Kenji Sato", 7800, 18, 19000.0),
        ("ST-008", "Online Storefront (APAC)", "Online", "Asia Pacific", "Sydney", "Priya Nair", 0, 15, 0.0),
    ]
    return [
        {
            "store_id": s[0],
            "store_name": s[1],
            "store_type": s[2],
            "region": s[3],
            "city": s[4],
            "manager_name": s[5],
            "sq_ft": s[6],
            "employee_count": s[7],
            "monthly_rent_usd": s[8],
        }
        for s in stores
    ]


def build_dim_products() -> list[dict]:
    catalog = [
        ("PR-001", "SKU-EL-101", "Noise-Canceling Wireless Headphones", "Electronics", "Audio", "SoundCoreX", "SUP-01", 95.0, 199.0, 40),
        ("PR-002", "SKU-EL-102", "4K USB-C Docking Station", "Electronics", "Accessories", "PortFlow", "SUP-01", 58.0, 129.0, 35),
        ("PR-003", "SKU-EL-103", "Mechanical Tactile Keyboard", "Electronics", "Peripherals", "KeyCraft", "SUP-01", 45.0, 109.0, 45),
        ("PR-004", "SKU-EL-104", "27-Inch IPS QHD Monitor", "Electronics", "Displays", "VisionPeak", "SUP-01", 185.0, 329.0, 20),
        ("PR-005", "SKU-EL-105", "Smart Fitness Watch Pro", "Electronics", "Wearables", "PulseTrack", "SUP-01", 110.0, 249.0, 30),
        ("PR-006", "SKU-HK-201", "Espresso Barista Machine", "Home & Kitchen", "Appliances", "BrewMaster", "SUP-06", 160.0, 349.0, 18),
        ("PR-007", "SKU-HK-202", "Digital Air Fryer 6L", "Home & Kitchen", "Appliances", "CrispChef", "SUP-02", 52.0, 119.0, 35),
        ("PR-008", "SKU-HK-203", "Insulated Steel Tumbler Set", "Home & Kitchen", "Drinkware", "ThermoPeak", "SUP-02", 12.0, 34.0, 75),
        ("PR-009", "SKU-HK-204", "HEPA Smart Air Purifier", "Home & Kitchen", "Climate", "PureBreeze", "SUP-02", 85.0, 179.0, 25),
        ("PR-010", "SKU-AP-301", "Waterproof Commuter Jacket", "Apparel", "Outerwear", "NorthTrail", "SUP-03", 48.0, 135.0, 30),
        ("PR-011", "SKU-AP-302", "Merino Crewneck Sweater", "Apparel", "Knitwear", "LoomCraft", "SUP-03", 32.0, 89.0, 40),
        ("PR-012", "SKU-AP-303", "All-Terrain Running Shoes", "Apparel", "Footwear", "StrideLab", "SUP-05", 44.0, 125.0, 45),
        ("PR-013", "SKU-OF-401", "Ergonomic Mesh Office Chair", "Office Supplies", "Furniture", "PosturePro", "SUP-04", 145.0, 299.0, 15),
        ("PR-014", "SKU-OF-402", "Dual-Motor Standing Desk Frame", "Office Supplies", "Furniture", "ElevateWork", "SUP-04", 190.0, 389.0, 12),
        ("PR-015", "SKU-OF-403", "LED Architect Desk Lamp", "Office Supplies", "Lighting", "LumenDesk", "SUP-04", 21.0, 54.0, 50),
        ("PR-016", "SKU-SP-501", "Adjustable Dumbbell Pair (24kg)", "Sports", "Strength", "IronFlex", "SUP-05", 92.0, 215.0, 20),
        ("PR-017", "SKU-SP-502", "Non-Slip Cork Yoga Mat", "Sports", "Fitness", "ZenForm", "SUP-05", 18.0, 49.0, 60),
        ("PR-018", "SKU-SP-503", "Carbon Trekking Poles", "Sports", "Outdoor", "PeakGear", "SUP-05", 29.0, 75.0, 35),
        ("PR-019", "SKU-EL-106", "Portable SSD 2TB NVMe", "Electronics", "Storage", "FlashVault", "SUP-01", 88.0, 189.0, 30),
        ("PR-020", "SKU-HK-205", "Pour-Over Electric Kettle", "Home & Kitchen", "Appliances", "BrewMaster", "SUP-06", 34.0, 79.0, 40),
    ]
    return [
        {
            "product_id": p[0],
            "sku": p[1],
            "product_name": p[2],
            "category": p[3],
            "sub_category": p[4],
            "brand": p[5],
            "supplier_id": p[6],
            "unit_cost": p[7],
            "unit_price": p[8],
            "reorder_level": p[9],
        }
        for p in catalog
    ]


def build_dim_customers(rng: random.Random) -> list[dict]:
    first_names = [
        "Ava", "Liam", "Noah", "Emma", "Sophia", "Ethan", "Olivia", "Mason",
        "Isabella", "Lucas", "Mia", "Amelia", "Elijah", "Harper", "James", "Evelyn",
        "Aiden", "Aria", "Benjamin", "Chloe", "Zara", "Rohan", "Amina", "Daniel",
    ]
    last_names = [
        "Patel", "Smith", "Johnson", "Kim", "Garcia", "Chen", "Miller", "Davis",
        "Wilson", "Martinez", "Anderson", "Taylor", "Hernandez", "Moore", "Lee", "Khan",
        "Williams", "Brown", "Jones", "Clark", "Lewis", "Walker", "Hall", "Young",
    ]
    locations = [
        ("USA", "North America", "New York"),
        ("USA", "North America", "Seattle"),
        ("USA", "North America", "Chicago"),
        ("Canada", "North America", "Toronto"),
        ("UK", "Europe", "London"),
        ("Germany", "Europe", "Berlin"),
        ("France", "Europe", "Paris"),
        ("Singapore", "Asia Pacific", "Singapore"),
        ("Japan", "Asia Pacific", "Tokyo"),
        ("Australia", "Asia Pacific", "Sydney"),
    ]
    segments = ["Consumer", "Consumer", "Consumer", "Corporate", "Corporate", "VIP"]
    tiers = ["Bronze", "Bronze", "Silver", "Silver", "Gold", "Platinum"]
    channels = ["Organic Search", "Paid Social", "Email", "Referral", "In-Store"]

    customers = []
    for idx in range(1, NUM_CUSTOMERS + 1):
        fn = rng.choice(first_names)
        ln = rng.choice(last_names)
        country, region, city = rng.choice(locations)
        signup_offset = rng.randint(0, 600)
        signup_date = dt.date(2024, 1, 1) + dt.timedelta(days=signup_offset)
        seg = rng.choice(segments)
        tier = "Platinum" if seg == "VIP" and rng.random() < 0.6 else rng.choice(tiers)
        customers.append(
            {
                "customer_id": f"CU-{idx:04d}",
                "customer_name": f"{fn} {ln}",
                "email": f"{fn.lower()}.{ln.lower()}.{idx}@example.com",
                "segment": seg,
                "loyalty_tier": tier,
                "acquisition_channel": rng.choice(channels),
                "country": country,
                "region": region,
                "city": city,
                "signup_date": signup_date.isoformat(),
            }
        )
    return customers


def build_fact_sales(
    rng: random.Random,
    dim_dates: list[dict],
    dim_customers: list[dict],
    dim_products: list[dict],
    dim_stores: list[dict],
) -> list[dict]:
    payment_methods = ["Credit Card", "Credit Card", "Debit Card", "PayPal", "Apple Pay", "Wire Transfer"]
    shipping_methods = ["Standard", "Standard", "Express", "Same-Day", "In-Store Pickup"]
    statuses = ["Completed"] * 88 + ["Shipped"] * 7 + ["Returned"] * 5

    weighted_dates = []
    for d in dim_dates:
        weight = 3 if d["month"] in (11, 12) else (2 if d["month"] in (6, 7) else 1)
        weighted_dates.extend([d] * weight)

    facts = []
    for i in range(1, NUM_ORDERS + 1):
        d = rng.choice(weighted_dates)
        c = rng.choice(dim_customers)
        p = rng.choice(dim_products)
        matching_stores = [s for s in dim_stores if s["region"] == c["region"]]
        s = rng.choice(matching_stores) if matching_stores and rng.random() < 0.75 else rng.choice(dim_stores)

        qty = rng.choices([1, 2, 3, 4, 5], weights=[55, 25, 10, 6, 4])[0]
        if c["segment"] == "Corporate" and rng.random() < 0.35:
            qty += rng.randint(1, 4)

        discount_pct = rng.choices([0.0, 0.05, 0.10, 0.15, 0.20], weights=[50, 20, 15, 10, 5])[0]
        if c["segment"] == "VIP" and discount_pct == 0.0:
            discount_pct = 0.05

        unit_price = p["unit_price"]
        unit_cost = p["unit_cost"]
        gross_amount = round(qty * unit_price, 2)
        discount_amount = round(gross_amount * discount_pct, 2)
        net_revenue = round(gross_amount - discount_amount, 2)
        total_cost = round(qty * unit_cost, 2)
        profit = round(net_revenue - total_cost, 2)
        ship = "In-Store Pickup" if s["store_type"] != "Online" and rng.random() < 0.6 else rng.choice(shipping_methods[:4])

        facts.append(
            {
                "order_line_id": i,
                "order_id": f"ORD-{10000 + i}",
                "date_key": d["date_key"],
                "order_date": d["full_date"],
                "customer_id": c["customer_id"],
                "product_id": p["product_id"],
                "store_id": s["store_id"],
                "payment_method": rng.choice(payment_methods),
                "shipping_method": ship,
                "quantity": qty,
                "unit_price": unit_price,
                "discount_pct": discount_pct,
                "gross_amount": gross_amount,
                "discount_amount": discount_amount,
                "net_revenue": net_revenue,
                "total_cost": total_cost,
                "profit": profit,
                "order_status": rng.choice(statuses),
            }
        )
    return facts


def build_fact_inventory(
    rng: random.Random,
    dim_dates: list[dict],
    dim_products: list[dict],
    dim_stores: list[dict],
) -> list[dict]:
    # Monthly end-of-month / 1st-of-month inventory snapshots across all stores & products
    month_dates = [d for d in dim_dates if d["full_date"].endswith("-01")]
    rows = []
    snap_id = 1
    for d in month_dates:
        for s in dim_stores:
            store_scale = 2.0 if s["store_type"] == "Online" else (1.3 if s["store_type"] == "Flagship" else 0.9)
            for p in dim_products:
                base_reorder = int(p["reorder_level"] * store_scale)
                # Occasional stockouts in Q4 or random supply dips
                if rng.random() < 0.08:
                    stock_on_hand = rng.randint(0, max(2, int(base_reorder * 0.3)))
                else:
                    stock_on_hand = rng.randint(int(base_reorder * 0.6), int(base_reorder * 3.2))

                stockout_flag = 1 if stock_on_hand <= 3 else 0
                units_on_order = rng.randint(base_reorder, base_reorder * 2) if stock_on_hand < base_reorder else 0
                avg_daily_demand = max(1.0, round(base_reorder / 18.0, 2))
                days_of_supply = round(stock_on_hand / avg_daily_demand, 1)
                inv_value = round(stock_on_hand * p["unit_cost"], 2)

                rows.append(
                    {
                        "snapshot_id": snap_id,
                        "date_key": d["date_key"],
                        "snapshot_date": d["full_date"],
                        "store_id": s["store_id"],
                        "product_id": p["product_id"],
                        "stock_on_hand": stock_on_hand,
                        "units_on_order": units_on_order,
                        "reorder_level": base_reorder,
                        "stockout_flag": stockout_flag,
                        "days_of_supply": days_of_supply,
                        "inventory_value_usd": inv_value,
                    }
                )
                snap_id += 1
    return rows


def build_fact_marketing(rng: random.Random, dim_dates: list[dict]) -> list[dict]:
    month_dates = [d for d in dim_dates if d["full_date"].endswith("-01")]
    channels = [
        ("Google Ads", 1.8, 3.8),
        ("Meta Social", 1.4, 3.2),
        ("Email", 3.5, 6.5),
        ("Influencer", 1.2, 2.9),
        ("Affiliate", 2.2, 4.4),
    ]
    regions = ["North America", "Europe", "Asia Pacific"]
    rows = []
    cid = 1
    for d in month_dates:
        season_mult = 1.45 if d["month"] in (11, 12) else (1.15 if d["month"] in (6, 7) else 1.0)
        for ch_name, roas_min, roas_max in channels:
            for reg in regions:
                spend = round(rng.uniform(2500, 14000) * season_mult, 2)
                cpm = rng.uniform(6.0, 18.0)
                impressions = int((spend / cpm) * 1000)
                ctr = rng.uniform(0.012, 0.045)
                clicks = max(50, int(impressions * ctr))
                cvr = rng.uniform(0.02, 0.065)
                conversions = max(5, int(clicks * cvr))
                roas = round(rng.uniform(roas_min, roas_max), 2)
                attributed_rev = round(spend * roas, 2)
                rows.append(
                    {
                        "campaign_id": f"CMP-{cid:04d}",
                        "campaign_name": f"{d['year']}-{d['month']:02d} {ch_name} ({reg})",
                        "date_key": d["date_key"],
                        "campaign_date": d["full_date"],
                        "channel": ch_name,
                        "region": reg,
                        "spend_usd": spend,
                        "impressions": impressions,
                        "clicks": clicks,
                        "conversions": conversions,
                        "attributed_revenue_usd": attributed_rev,
                        "roas": roas,
                    }
                )
                cid += 1
    return rows


def build_fact_support(rng: random.Random, fact_sales: list[dict]) -> list[dict]:
    issues = ["Delivery Delay", "Damaged Item", "Billing", "Return Request", "Product Inquiry"]
    priorities = ["Low", "Low", "Medium", "Medium", "High", "Urgent"]
    statuses = ["Resolved"] * 82 + ["Open"] * 12 + ["Escalated"] * 6

    sampled_orders = rng.sample(fact_sales, k=min(NUM_TICKETS, len(fact_sales)))
    rows = []
    for idx, order in enumerate(sampled_orders, start=1):
        issue = "Return Request" if order["order_status"] == "Returned" else rng.choice(issues)
        prio = rng.choice(priorities)
        res_hours = round(rng.uniform(2.0, 72.0) * (1.4 if prio in ("High", "Urgent") else 0.9), 1)
        csat = rng.choices([1, 2, 3, 4, 5], weights=[5, 8, 15, 32, 40])[0]
        rows.append(
            {
                "ticket_id": f"TKT-{idx:05d}",
                "date_key": order["date_key"],
                "ticket_date": order["order_date"],
                "customer_id": order["customer_id"],
                "order_id": order["order_id"],
                "issue_category": issue,
                "priority": prio,
                "resolution_hours": res_hours,
                "csat_score": csat,
                "status": rng.choice(statuses),
            }
        )
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def build_sqlite(db_path: Path, tables: dict[str, list[dict]]) -> None:
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")

    cur.executescript(
        """
        CREATE TABLE dim_date (
            date_key INTEGER PRIMARY KEY,
            full_date TEXT NOT NULL,
            year INTEGER NOT NULL,
            quarter TEXT NOT NULL,
            month INTEGER NOT NULL,
            month_name TEXT NOT NULL,
            day_of_week TEXT NOT NULL,
            is_weekend INTEGER NOT NULL
        );

        CREATE TABLE dim_suppliers (
            supplier_id TEXT PRIMARY KEY,
            supplier_name TEXT NOT NULL,
            country TEXT NOT NULL,
            lead_time_days INTEGER NOT NULL,
            reliability_score REAL NOT NULL
        );

        CREATE TABLE dim_customers (
            customer_id TEXT PRIMARY KEY,
            customer_name TEXT NOT NULL,
            email TEXT NOT NULL,
            segment TEXT NOT NULL,
            loyalty_tier TEXT NOT NULL,
            acquisition_channel TEXT NOT NULL,
            country TEXT NOT NULL,
            region TEXT NOT NULL,
            city TEXT NOT NULL,
            signup_date TEXT NOT NULL
        );

        CREATE TABLE dim_products (
            product_id TEXT PRIMARY KEY,
            sku TEXT NOT NULL,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            sub_category TEXT NOT NULL,
            brand TEXT NOT NULL,
            supplier_id TEXT NOT NULL REFERENCES dim_suppliers(supplier_id),
            unit_cost REAL NOT NULL,
            unit_price REAL NOT NULL,
            reorder_level INTEGER NOT NULL
        );

        CREATE TABLE dim_stores (
            store_id TEXT PRIMARY KEY,
            store_name TEXT NOT NULL,
            store_type TEXT NOT NULL,
            region TEXT NOT NULL,
            city TEXT NOT NULL,
            manager_name TEXT NOT NULL,
            sq_ft INTEGER NOT NULL,
            employee_count INTEGER NOT NULL,
            monthly_rent_usd REAL NOT NULL
        );

        CREATE TABLE fact_sales (
            order_line_id INTEGER PRIMARY KEY,
            order_id TEXT NOT NULL,
            date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
            order_date TEXT NOT NULL,
            customer_id TEXT NOT NULL REFERENCES dim_customers(customer_id),
            product_id TEXT NOT NULL REFERENCES dim_products(product_id),
            store_id TEXT NOT NULL REFERENCES dim_stores(store_id),
            payment_method TEXT NOT NULL,
            shipping_method TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            discount_pct REAL NOT NULL,
            gross_amount REAL NOT NULL,
            discount_amount REAL NOT NULL,
            net_revenue REAL NOT NULL,
            total_cost REAL NOT NULL,
            profit REAL NOT NULL,
            order_status TEXT NOT NULL
        );

        CREATE TABLE fact_inventory (
            snapshot_id INTEGER PRIMARY KEY,
            date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
            snapshot_date TEXT NOT NULL,
            store_id TEXT NOT NULL REFERENCES dim_stores(store_id),
            product_id TEXT NOT NULL REFERENCES dim_products(product_id),
            stock_on_hand INTEGER NOT NULL,
            units_on_order INTEGER NOT NULL,
            reorder_level INTEGER NOT NULL,
            stockout_flag INTEGER NOT NULL,
            days_of_supply REAL NOT NULL,
            inventory_value_usd REAL NOT NULL
        );

        CREATE TABLE fact_marketing_campaigns (
            campaign_id TEXT PRIMARY KEY,
            campaign_name TEXT NOT NULL,
            date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
            campaign_date TEXT NOT NULL,
            channel TEXT NOT NULL,
            region TEXT NOT NULL,
            spend_usd REAL NOT NULL,
            impressions INTEGER NOT NULL,
            clicks INTEGER NOT NULL,
            conversions INTEGER NOT NULL,
            attributed_revenue_usd REAL NOT NULL,
            roas REAL NOT NULL
        );

        CREATE TABLE fact_customer_support (
            ticket_id TEXT PRIMARY KEY,
            date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
            ticket_date TEXT NOT NULL,
            customer_id TEXT NOT NULL REFERENCES dim_customers(customer_id),
            order_id TEXT NOT NULL,
            issue_category TEXT NOT NULL,
            priority TEXT NOT NULL,
            resolution_hours REAL NOT NULL,
            csat_score INTEGER NOT NULL,
            status TEXT NOT NULL
        );
        """
    )

    for table_name, rows in tables.items():
        cols = list(rows[0].keys())
        placeholders = ", ".join(["?"] * len(cols))
        sql = f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES ({placeholders})"
        cur.executemany(sql, [tuple(r[c] for c in cols) for r in rows])

    cur.executescript(
        """
        CREATE VIEW vw_sales_enriched AS
        SELECT
            f.order_line_id, f.order_id, f.order_date,
            d.year, d.quarter, d.month, d.month_name, d.is_weekend,
            c.customer_id, c.customer_name, c.segment AS customer_segment,
            c.loyalty_tier, c.acquisition_channel, c.country AS customer_country, c.region AS customer_region,
            p.product_id, p.product_name, p.category, p.sub_category, p.brand,
            s.store_id, s.store_name, s.store_type, s.region AS store_region,
            f.payment_method, f.shipping_method, f.quantity, f.unit_price, f.discount_pct,
            f.gross_amount, f.discount_amount, f.net_revenue, f.total_cost, f.profit, f.order_status
        FROM fact_sales f
        JOIN dim_date d ON f.date_key = d.date_key
        JOIN dim_customers c ON f.customer_id = c.customer_id
        JOIN dim_products p ON f.product_id = p.product_id
        JOIN dim_stores s ON f.store_id = s.store_id;

        CREATE VIEW vw_inventory_health AS
        SELECT
            i.snapshot_id, i.snapshot_date, d.year, d.quarter, d.month, d.month_name,
            s.store_id, s.store_name, s.store_type, s.region,
            p.product_id, p.product_name, p.category, p.brand,
            sup.supplier_name, sup.lead_time_days, sup.reliability_score,
            i.stock_on_hand, i.units_on_order, i.reorder_level, i.stockout_flag,
            i.days_of_supply, i.inventory_value_usd
        FROM fact_inventory i
        JOIN dim_date d ON i.date_key = d.date_key
        JOIN dim_stores s ON i.store_id = s.store_id
        JOIN dim_products p ON i.product_id = p.product_id
        JOIN dim_suppliers sup ON p.supplier_id = sup.supplier_id;

        CREATE VIEW vw_marketing_roi AS
        SELECT
            m.campaign_id, m.campaign_name, m.campaign_date,
            d.year, d.quarter, d.month, d.month_name,
            m.channel, m.region, m.spend_usd, m.impressions, m.clicks,
            m.conversions, m.attributed_revenue_usd, m.roas
        FROM fact_marketing_campaigns m
        JOIN dim_date d ON m.date_key = d.date_key;

        CREATE VIEW vw_support_experience AS
        SELECT
            t.ticket_id, t.ticket_date, d.year, d.quarter, d.month, d.month_name,
            c.customer_id, c.customer_name, c.segment AS customer_segment, c.loyalty_tier, c.region,
            t.order_id, t.issue_category, t.priority, t.resolution_hours, t.csat_score, t.status
        FROM fact_customer_support t
        JOIN dim_date d ON t.date_key = d.date_key
        JOIN dim_customers c ON t.customer_id = c.customer_id;
        """
    )

    conn.commit()
    conn.close()


def build_duckdb(duckdb_path: Path, csv_dir: Path, table_names: list[str]) -> bool:
    try:
        import duckdb  # type: ignore
    except ImportError:
        return False

    if duckdb_path.exists():
        duckdb_path.unlink()

    con = duckdb.connect(str(duckdb_path))
    for table in table_names:
        csv_file = (csv_dir / f"{table}.csv").as_posix()
        con.execute(f"CREATE TABLE {table} AS SELECT * FROM read_csv_auto('{csv_file}', header=true);")

    con.execute(
        """
        CREATE VIEW vw_sales_enriched AS
        SELECT
            f.order_line_id, f.order_id, CAST(f.order_date AS DATE) AS order_date,
            d.year, d.quarter, d.month, d.month_name, d.is_weekend,
            c.customer_id, c.customer_name, c.segment AS customer_segment,
            c.loyalty_tier, c.acquisition_channel, c.country AS customer_country, c.region AS customer_region,
            p.product_id, p.product_name, p.category, p.sub_category, p.brand,
            s.store_id, s.store_name, s.store_type, s.region AS store_region,
            f.payment_method, f.shipping_method, f.quantity, f.unit_price, f.discount_pct,
            f.gross_amount, f.discount_amount, f.net_revenue, f.total_cost, f.profit, f.order_status
        FROM fact_sales f
        JOIN dim_date d ON f.date_key = d.date_key
        JOIN dim_customers c ON f.customer_id = c.customer_id
        JOIN dim_products p ON f.product_id = p.product_id
        JOIN dim_stores s ON f.store_id = s.store_id;

        CREATE VIEW vw_inventory_health AS
        SELECT
            i.snapshot_id, CAST(i.snapshot_date AS DATE) AS snapshot_date,
            d.year, d.quarter, d.month, d.month_name,
            s.store_id, s.store_name, s.store_type, s.region,
            p.product_id, p.product_name, p.category, p.brand,
            sup.supplier_name, sup.lead_time_days, sup.reliability_score,
            i.stock_on_hand, i.units_on_order, i.reorder_level, i.stockout_flag,
            i.days_of_supply, i.inventory_value_usd
        FROM fact_inventory i
        JOIN dim_date d ON i.date_key = d.date_key
        JOIN dim_stores s ON i.store_id = s.store_id
        JOIN dim_products p ON i.product_id = p.product_id
        JOIN dim_suppliers sup ON p.supplier_id = sup.supplier_id;

        CREATE VIEW vw_marketing_roi AS
        SELECT
            m.campaign_id, m.campaign_name, CAST(m.campaign_date AS DATE) AS campaign_date,
            d.year, d.quarter, d.month, d.month_name,
            m.channel, m.region, m.spend_usd, m.impressions, m.clicks,
            m.conversions, m.attributed_revenue_usd, m.roas
        FROM fact_marketing_campaigns m
        JOIN dim_date d ON m.date_key = d.date_key;

        CREATE VIEW vw_support_experience AS
        SELECT
            t.ticket_id, CAST(t.ticket_date AS DATE) AS ticket_date,
            d.year, d.quarter, d.month, d.month_name,
            c.customer_id, c.customer_name, c.segment AS customer_segment, c.loyalty_tier, c.region,
            t.order_id, t.issue_category, t.priority, t.resolution_hours, t.csat_score, t.status
        FROM fact_customer_support t
        JOIN dim_date d ON t.date_key = d.date_key
        JOIN dim_customers c ON t.customer_id = c.customer_id;
        """
    )
    con.close()
    return True


def main() -> None:
    rng = random.Random(SEED)
    CSV_DIR.mkdir(parents=True, exist_ok=True)

    dim_date = build_dim_date(START_DATE, END_DATE)
    dim_suppliers = build_dim_suppliers()
    dim_stores = build_dim_stores()
    dim_products = build_dim_products()
    dim_customers = build_dim_customers(rng)

    fact_sales = build_fact_sales(rng, dim_date, dim_customers, dim_products, dim_stores)
    fact_inventory = build_fact_inventory(rng, dim_date, dim_products, dim_stores)
    fact_marketing = build_fact_marketing(rng, dim_date)
    fact_support = build_fact_support(rng, fact_sales)

    tables = {
        "dim_date": dim_date,
        "dim_suppliers": dim_suppliers,
        "dim_stores": dim_stores,
        "dim_products": dim_products,
        "dim_customers": dim_customers,
        "fact_sales": fact_sales,
        "fact_inventory": fact_inventory,
        "fact_marketing_campaigns": fact_marketing,
        "fact_customer_support": fact_support,
    }

    for name, rows in tables.items():
        write_csv(CSV_DIR / f"{name}.csv", rows)

    build_sqlite(SQLITE_PATH, tables)
    duck_created = build_duckdb(DUCKDB_PATH, CSV_DIR, list(tables.keys()))

    print(f"Generated CSVs in: {CSV_DIR}")
    print(f"Generated SQLite DB: {SQLITE_PATH}")
    print(f"Generated DuckDB DB: {DUCKDB_PATH if duck_created else 'skipped'}")
    for name, rows in tables.items():
        print(f"  - {name}: {len(rows)} rows")


if __name__ == "__main__":
    main()
