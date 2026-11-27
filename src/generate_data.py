"""Generate a realistic Online Retail transactions dataset with intentional edge cases.

Creates ``data/raw/online_retail_transactions.csv`` modeled after the UCI Online Retail II
schema, including intentional data-quality edge cases so the cleaning pipeline, SQL scripts,
and test suite exercise real-world scenarios:
- Missing CustomerID rows
- Cancelled / refund invoices (InvoiceNo starting with 'C', negative Quantity)
- Full-refund customers (net spend <= 0)
- Exact duplicate line items
- Zero or negative UnitPrice anomalies
- Dirty country whitespace / case variations and mixed date string formats
- Single-order customers and deliberate ties in Recency, Frequency, and Monetary values
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import random

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw" / "online_retail_transactions.csv"

PRODUCTS = [
    ("SKU101", "Wireless Noise-Cancelling Headphones", "Electronics", 79.99),
    ("SKU102", "USB-C Fast Charging Hub", "Electronics", 34.50),
    ("SKU103", "Ergonomic Aluminum Laptop Stand", "Electronics", 49.00),
    ("SKU104", "Mechanical Keyboard Compact", "Electronics", 89.00),
    ("SKU201", "Ceramic Pour-Over Coffee Set", "Home & Kitchen", 42.00),
    ("SKU202", "Insulated Stainless Travel Tumbler", "Home & Kitchen", 24.99),
    ("SKU203", "Bamboo Kitchen Organizer Tray", "Home & Kitchen", 29.50),
    ("SKU204", "Smart LED Desk Lamp", "Home & Kitchen", 54.00),
    ("SKU301", "Merino Wool Crewneck Sweater", "Apparel", 68.00),
    ("SKU302", "Waterproof Commuter Backpack", "Accessories", 74.50),
    ("SKU303", "Polarized Classic Sunglasses", "Accessories", 39.00),
    ("SKU304", "Canvas Everyday Tote Bag", "Accessories", 22.00),
    ("SKU401", "Hardcover Dot-Grid Journal", "Stationery", 16.50),
    ("SKU402", "Fine-Tip Gel Pen Set (12 Pack)", "Stationery", 14.00),
    ("SKU403", "Desk Pad Vegan Leather", "Stationery", 28.00),
    ("SKU501", "Organic Matcha Gift Tin", "Gourmet", 32.00),
    ("SKU502", "Artisan Dark Chocolate Box", "Gourmet", 26.00),
    ("SKU503", "Cold Brew Concentrate Bottle", "Gourmet", 19.50),
]

COUNTRIES = [
    ("United Kingdom", 0.42),
    ("United States", 0.22),
    ("Germany", 0.12),
    ("France", 0.09),
    ("Canada", 0.06),
    ("Australia", 0.05),
    ("Netherlands", 0.04),
]

CHANNELS = ["Web Store", "Mobile App", "Marketplace"]

CUSTOMER_ARCHETYPES = [
    # (label, share, orders_range, recency_days_range, qty_range)
    ("vip", 0.14, (7, 16), (1, 35), (2, 6)),
    ("loyal", 0.22, (4, 8), (15, 95), (1, 5)),
    ("recent_new", 0.16, (1, 2), (1, 45), (1, 3)),
    ("mid_regular", 0.20, (2, 4), (50, 150), (1, 4)),
    ("cooling_at_risk", 0.14, (3, 6), (145, 290), (2, 5)),
    ("dormant", 0.14, (1, 2), (170, 355), (1, 2)),
]


def generate_raw_transactions(
    output_path: Path = RAW_DATA_PATH,
    seed: int = 42,
    n_customers: int = 1200,
) -> pd.DataFrame:
    """Create deterministic synthetic online retail dataset and write to CSV."""
    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)

    reference_date = datetime(2025, 11, 20, 18, 0, 0)
    country_names = [c[0] for c in COUNTRIES]
    country_probs = [c[1] for c in COUNTRIES]

    rows: list[dict[str, object]] = []
    invoice_counter = 500001
    refund_counter = 1001

    archetype_labels = [a[0] for a in CUSTOMER_ARCHETYPES]
    archetype_probs = [a[1] for a in CUSTOMER_ARCHETYPES]
    archetype_map = {a[0]: a for a in CUSTOMER_ARCHETYPES}

    valid_orders_by_customer: dict[str, list[tuple[str, str, str, int, float, datetime, str, str]]] = {}

    for idx in range(1, n_customers + 1):
        cust_id = f"C{10000 + idx}"
        country = str(rng.choice(country_names, p=country_probs))
        preferred_channel = str(rng.choice(CHANNELS, p=[0.52, 0.34, 0.14]))

        if idx <= 20:
            # Guarantee explicit single-order customers and tied pairs for test cases
            n_orders = 1 if idx <= 12 else 3
            last_days_ago = 12 if idx <= 6 else (90 if idx <= 12 else 25)
        else:
            arch_name = str(rng.choice(archetype_labels, p=archetype_probs))
            _, _, ord_rng, rec_rng, _ = archetype_map[arch_name]
            n_orders = int(rng.integers(ord_rng[0], ord_rng[1] + 1))
            last_days_ago = int(rng.integers(rec_rng[0], rec_rng[1] + 1))

        last_order_dt = reference_date - timedelta(
            days=last_days_ago,
            hours=int(rng.integers(0, 12)),
            minutes=int(rng.integers(0, 60)),
        )

        # Build chronological order timestamps ending on last_order_dt
        order_dates = [last_order_dt]
        for _ in range(n_orders - 1):
            gap = int(rng.integers(7, 48))
            prev_dt = order_dates[-1] - timedelta(days=gap)
            floor_dt = reference_date - timedelta(days=364)
            order_dates.append(max(prev_dt, floor_dt))
        order_dates.sort()

        for ord_dt in order_dates:
            inv_no = f"INV{invoice_counter}"
            invoice_counter += 1
            channel = preferred_channel if rng.random() < 0.8 else str(rng.choice(CHANNELS))
            n_lines = 1 if idx <= 12 else int(rng.integers(1, 5))
            chosen_products = py_rng.sample(PRODUCTS, k=n_lines)

            for stock_code, desc, category, base_price in chosen_products:
                if idx <= 12:
                    qty = 2
                    unit_price = 50.00  # Deliberate Monetary ties ($100.00)
                else:
                    qty = int(rng.integers(1, 6))
                    unit_price = round(base_price * float(rng.uniform(0.95, 1.05)), 2)

                row = {
                    "InvoiceNo": inv_no,
                    "StockCode": stock_code,
                    "Description": desc,
                    "Category": category,
                    "Quantity": qty,
                    "InvoiceDate": ord_dt.strftime("%Y-%m-%d %H:%M:%S"),
                    "UnitPrice": unit_price,
                    "CustomerID": cust_id,
                    "Country": country,
                    "Channel": channel,
                }
                rows.append(row)
                valid_orders_by_customer.setdefault(cust_id, []).append(
                    (inv_no, stock_code, desc, qty, unit_price, ord_dt, country, channel)
                )

    # Inject partial refunds (~3.2% of invoices for customers with >1 line or >1 order)
    refund_candidates = [
        cid for cid, lines in valid_orders_by_customer.items()
        if int(cid[1:]) > 10020 and len(lines) >= 2
    ]
    for cid in py_rng.sample(refund_candidates, k=min(180, len(refund_candidates))):
        orig = valid_orders_by_customer[cid][-1]
        _, stock_code, desc, qty, unit_price, ord_dt, country, channel = orig
        refund_dt = min(ord_dt + timedelta(days=int(rng.integers(1, 8))), reference_date)
        cat = next(p[2] for p in PRODUCTS if p[0] == stock_code)
        rows.append(
            {
                "InvoiceNo": f"C{refund_counter}",
                "StockCode": stock_code,
                "Description": desc,
                "Category": cat,
                "Quantity": -max(1, qty // 2),
                "InvoiceDate": refund_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "UnitPrice": unit_price,
                "CustomerID": cid,
                "Country": country,
                "Channel": channel,
            }
        )
        refund_counter += 1

    # Inject 3 full-refund / zero-net-spend customers (explicit edge case)
    for extra_id in ["C99001", "C99002", "C99003"]:
        buy_dt = reference_date - timedelta(days=25)
        ref_dt = reference_date - timedelta(days=20)
        rows.append(
            {
                "InvoiceNo": f"INV{invoice_counter}",
                "StockCode": "SKU101",
                "Description": "Wireless Noise-Cancelling Headphones",
                "Category": "Electronics",
                "Quantity": 1,
                "InvoiceDate": buy_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "UnitPrice": 79.99,
                "CustomerID": extra_id,
                "Country": "United Kingdom",
                "Channel": "Web Store",
            }
        )
        rows.append(
            {
                "InvoiceNo": f"C{refund_counter}",
                "StockCode": "SKU101",
                "Description": "Wireless Noise-Cancelling Headphones",
                "Category": "Electronics",
                "Quantity": -1,
                "InvoiceDate": ref_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "UnitPrice": 79.99,
                "CustomerID": extra_id,
                "Country": "United Kingdom",
                "Channel": "Web Store",
            }
        )
        invoice_counter += 1
        refund_counter += 1

    # Inject dirty rows: missing CustomerID (guest checkouts)
    for i in range(280):
        prod = PRODUCTS[i % len(PRODUCTS)]
        dt = reference_date - timedelta(days=int(rng.integers(1, 350)))
        rows.append(
            {
                "InvoiceNo": f"INV{invoice_counter}",
                "StockCode": prod[0],
                "Description": prod[1],
                "Category": prod[2],
                "Quantity": int(rng.integers(1, 4)),
                "InvoiceDate": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "UnitPrice": prod[3],
                "CustomerID": "",
                "Country": "United Kingdom",
                "Channel": "Web Store",
            }
        )
        invoice_counter += 1

    # Inject zero / negative UnitPrice anomalies
    for i in range(45):
        prod = PRODUCTS[i % len(PRODUCTS)]
        dt = reference_date - timedelta(days=int(rng.integers(5, 300)))
        rows.append(
            {
                "InvoiceNo": f"INV{invoice_counter}",
                "StockCode": prod[0],
                "Description": prod[1],
                "Category": prod[2],
                "Quantity": 1,
                "InvoiceDate": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "UnitPrice": 0.0 if i % 2 == 0 else -12.50,
                "CustomerID": f"C{10025 + i}",
                "Country": "United States",
                "Channel": "Web Store",
            }
        )
        invoice_counter += 1

    # Inject exact duplicate rows
    duplicate_indices = py_rng.sample(range(min(len(rows), 2000)), k=95)
    for dup_idx in duplicate_indices:
        rows.append(dict(rows[dup_idx]))

    # Inject country formatting inconsistencies & mixed date formats on small subset
    dirty_country_map = {
        "United Kingdom": "  united kingdom ",
        "United States": "USA",
        "Germany": "germany ",
    }
    for i in range(0, min(len(rows), 400), 10):
        c = str(rows[i]["Country"])
        if c in dirty_country_map:
            rows[i]["Country"] = dirty_country_map[c]
        dt_parsed = datetime.strptime(str(rows[i]["InvoiceDate"]), "%Y-%m-%d %H:%M:%S")
        rows[i]["InvoiceDate"] = dt_parsed.strftime("%d/%m/%Y %H:%M")

    df = pd.DataFrame(rows)
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


if __name__ == "__main__":
    generated = generate_raw_transactions()
    print(f"Generated {len(generated):,} raw rows at {RAW_DATA_PATH}")
