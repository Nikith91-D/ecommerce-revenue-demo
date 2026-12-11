import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

DB_NAME = "analytics.db"

def generate_messy_raw_data():
    """Simulates raw, messy CSV exports from Shopify & Ad Platforms."""
    np.random.seed(42)
    n_rows = 450
    base_date = datetime(2026, 11, 1)
    
    channels = ["Meta Ads", "meta_ads", "Google Search", "Email/Klaviyo", "Organic", None]
    statuses = ["Completed", "Completed", "Completed", "Refunded", "Chargeback"]
    
    data = {
        "order_id": [f"ORD-{1000 + i}" for i in range(n_rows)],
        "order_date": [(base_date + timedelta(days=np.random.randint(0, 40))).strftime("%Y-%m-%d") for _ in range(n_rows)],
        "customer_email": [f"buyer{np.random.randint(1, 220)}@example.com" for _ in range(n_rows)],
        "gross_amount": [f"${np.random.uniform(45, 320):.2f}" for _ in range(n_rows)],
        "ad_spend_allocated": np.round(np.random.uniform(8, 65, n_rows), 2),
        "channel": np.random.choice(channels, n_rows, p=[0.30, 0.15, 0.25, 0.15, 0.10, 0.05]),
        "status": np.random.choice(statuses, n_rows, p=[0.84, 0.05, 0.03, 0.06, 0.02])
    }
    df = pd.DataFrame(data)
    # Inject intentional duplicate rows to demonstrate automated deduplication
    duplicates = df.iloc[:18].copy()
    return pd.concat([df, duplicates], ignore_index=True)

def run_etl_pipeline():
    raw_df = generate_messy_raw_data()
    raw_count = len(raw_df)

    # 1. Automated Deduplication
    clean_df = raw_df.drop_duplicates(subset=["order_id"], keep="first").copy()
    duplicates_removed = raw_count - len(clean_df)

    # 2. Currency String Cleaning & Type Casting
    clean_df["gross_amount"] = (
        clean_df["gross_amount"]
        .str.replace("$", "", regex=False)
        .astype(float)
    )

    # 3. Channel Standardization (Fixing 'meta_ads' & nulls)
    channel_map = {
        "meta_ads": "Meta Ads",
        "Meta Ads": "Meta Ads",
        "Google Search": "Google Search",
        "Email/Klaviyo": "Email / Klaviyo",
        "Organic": "Organic"
    }
    clean_df["channel"] = clean_df["channel"].map(channel_map).fillna("Direct / Unattributed")

    # 4. Net Revenue & Margin Calculation (2.9% + $0.30 payment gateway fee)
    clean_df["gateway_fee"] = np.round(clean_df["gross_amount"] * 0.029 + 0.30, 2)
    clean_df["net_revenue"] = np.where(
        clean_df["status"] == "Completed",
        np.round(clean_df["gross_amount"] - clean_df["gateway_fee"], 2),
        -clean_df["gateway_fee"]  # Refunds/Chargebacks lose the processing fee
    )
    clean_df["net_profit"] = np.round(clean_df["net_revenue"] - clean_df["ad_spend_allocated"], 2)

    # 5. Load into SQLite Warehouse
    conn = sqlite3.connect(DB_NAME)
    clean_df.to_sql("fact_orders", conn, if_exists="replace", index=False)

    # 6. Create SQL Summary View for Executive Reporting
    conn.execute("DROP VIEW IF EXISTS vw_channel_performance;")
    conn.execute("""
        CREATE VIEW vw_channel_performance AS
        SELECT 
            channel,
            COUNT(order_id) AS total_orders,
            SUM(CASE WHEN status != 'Completed' THEN 1 ELSE 0 END) AS leaked_orders,
            ROUND(SUM(gross_amount), 2) AS gross_sales,
            ROUND(SUM(net_revenue), 2) AS net_revenue,
            ROUND(SUM(ad_spend_allocated), 2) AS total_ad_spend,
            ROUND(SUM(net_profit), 2) AS true_net_profit,
            ROUND(SUM(net_revenue) / NULLIF(SUM(ad_spend_allocated), 0), 2) AS true_roas
        FROM fact_orders
        GROUP BY channel
        ORDER BY true_net_profit DESC;
    """)
    conn.commit()
    conn.close()

    return {
        "raw_rows": raw_count,
        "clean_rows": len(clean_df),
        "duplicates_caught": duplicates_removed
    }

if __name__ == "__main__":
    stats = run_etl_pipeline()
    print(f"ETL Complete: Processed {stats['raw_rows']} raw rows -> {stats['clean_rows']} clean orders ({stats['duplicates_caught']} duplicates removed).")