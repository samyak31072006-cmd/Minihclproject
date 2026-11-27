# Customer Segmentation using RFM (Recency, Frequency, Monetary)

An industry-grade **Retail & E-Commerce Data Analysis** project implementing end-to-end **RFM Customer Segmentation** across **Python (`pandas`)**, **SQL (`Oracle SQL` & `SQLite NTILE(5)`)**, and **Interactive Web Dashboards** (static GitHub Pages HTML + Streamlit Cloud + Power BI ready star-schema exports).

---

## Verified Key Results

- **Raw Records Audited:** `13,705` rows -> **`13,286` clean transactions** (`13,103` sales + `183` refund/cancellation lines)
- **Active Segmented Cohort:** **`1,200` customers** across **7 mutually exclusive segments**
- **Financial Reconciliation:** `$1,613,577.70` gross sales - `$10,843.93` refunds = **`$1,602,733.77` net revenue** (`$0.00` discrepancy across `fact_transactions`, `pandas` RFM, and SQLite `NTILE(5)`)
- **Python vs SQL Parity:** **100% match** across all `1,200` customers (`R_Score`, `F_Score`, `M_Score`, `Segment`)
- **Independent Verification:** **20 / 20 sample customers** independently recomputed via pure-Python scalar logic and reconciled (`reports/verification_20_customers.md`)
- **Pareto Revenue Concentration:** Top 20% (`240` Champions) deliver **45.0% (`$721,605.75`)** of total net revenue

### Visual Highlights

| Segment Customer vs Revenue Share | RFM Density Heatmap |
|---|---|
| ![Segment Share](reports/figures/segment_customer_vs_revenue_share.png) | ![RFM Heatmap](reports/figures/rfm_heatmap.png) |

![Pareto Curve](reports/figures/pareto_revenue_curve.png)

---

## Repository Structure

```text
customer-rfm-segmentation/
├── .gitignore
├── .gitattributes
├── .streamlit/config.toml            # Streamlit Cloud theme & headless server config
├── README.md
├── requirements.txt                  # Compatible with Python 3.10 - 3.14 & Streamlit Cloud
├── streamlit_app.py                  # Interactive Streamlit dashboard (relative paths only)
├── data/
│   ├── raw/
│   │   └── online_retail_transactions.csv
│   └── processed/
│       ├── dim_customer.csv          # Star schema dimension
│       ├── dim_product.csv           # Star schema dimension
│       ├── dim_date.csv              # Star schema calendar dimension
│       ├── fact_transactions.csv     # Cleaned fact table (sales + refunds)
│       ├── rfm_customer_segments.csv # Final customer RFM scores & segments
│       ├── segment_summary.csv       # Segment KPIs & shares
│       ├── dashboard_payload.json    # Pre-built JSON payload for dashboards
│       └── rfm_analytics.db          # SQLite database with SQL NTILE(5) verification
├── docs/
│   ├── index.html                    # Self-contained Plotly dashboard (GitHub Pages ready)
│   ├── PROBLEM_STATEMENT_AND_KPIS.md # Business problem, KPI formulas, segmentation rules
│   └── STAR_SCHEMA.md                # Kimball star schema & Mermaid ER diagram
├── notebooks/
│   └── rfm_analysis.ipynb            # Reproducible exploratory analysis notebook
├── powerbi/
│   └── POWER_BI_GUIDE.md             # Power BI import & DAX measures guide
├── reports/
│   ├── DATA_QUALITY_REPORT.md        # Row funnel & anomaly audit
│   ├── INSIGHTS_SUMMARY.md           # Executive findings & CRM action plan
│   ├── verification_20_customers.md  # 20-customer independent hand-check audit
│   ├── verification_20_customers.csv
│   ├── quarantined_raw_rows.csv
│   └── quarantined_refund_customers.csv
├── sql/
│   ├── oracle/
│   │   ├── 01_ddl_star_schema.sql    # Oracle 19c/21c/23ai DDL (tables, PK/FK, indexes)
│   │   ├── 02_online_retail.ctl      # SQL*Loader control file
│   │   ├── 02_load_staging.sql       # Cleansing & star schema load SQL
│   │   ├── 03_rfm_ntile_queries.sql  # Oracle NTILE(5), DENSE_RANK & segment aggregates
│   │   └── 04_views_and_kpi_summary.sql
│   └── sqlite/
│       └── rfm_queries.sql           # Runnable SQLite query suite
├── src/
│   ├── generate_data.py              # Deterministic dataset generator with edge cases
│   ├── rfm_pipeline.py               # Cleaning, Python RFM, SQLite NTILE parity & exports
│   ├── verify_rfm.py                 # 20-customer independent scalar verification
│   ├── build_static_dashboard.py     # Builds docs/index.html
│   └── build_notebook.py             # Generates notebooks/rfm_analysis.ipynb
└── tests/
    └── test_rfm_pipeline.py          # 10 automated unit & integration tests (unittest)
```

---

## Quickstart (Local)

```bash
# 1. Run end-to-end pipeline (cleaning + Python RFM + SQLite NTILE(5) parity + reports)
python3 -m src.rfm_pipeline

# 2. Rebuild static interactive dashboard (docs/index.html)
python3 -m src.build_static_dashboard

# 3. Run all 10 automated tests (zero external test runner required)
python3 -m unittest discover -s tests -v

# 4. Preview the interactive web dashboard locally (zero extra packages needed)
python3 -m http.server --directory docs 8080
# Then open http://localhost:8080
```

To run the Streamlit version locally:
```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

---

## Zero-Friction Deployment & Git Push Guide

This repository is engineered so you hit **zero errors** during `git push` or deployment:
- **Clean Git Hygiene:** `.gitignore` excludes `.venv/`, `__pycache__/`, `.DS_Store`, `.env`, and secrets; every tracked file is under `2 MB` (well below GitHub's 50 MB / 100 MB limits).
- **Relative Paths Only:** All Python scripts, notebooks, and `streamlit_app.py` resolve paths dynamically from `Path(__file__).resolve().parent`.
- **Self-Contained Artifacts:** Processed datasets and `docs/index.html` are pre-generated and committed cleanly, and `streamlit_app.py` also auto-runs the pipeline if `dashboard_payload.json` is absent.

### Option A: Push to GitHub

```bash
git remote add origin https://github.com/<YOUR_USERNAME>/customer-rfm-segmentation.git
git push -u origin main
```

### Option B: 1-Click Static Web Deployment (GitHub Pages — Free, Zero Backend)

1. Push this repo to GitHub (`git push -u origin main`).
2. Open your repo on GitHub -> **Settings** -> **Pages**.
3. Under **Build and deployment**, select **Deploy from a branch**.
4. Choose Branch: **`main`**, Folder: **`/docs`**, and click **Save**.
5. Your interactive Plotly dashboard (`docs/index.html`) goes live at `https://<YOUR_USERNAME>.github.io/customer-rfm-segmentation/`.

*(Works identically with **Netlify** or **Vercel** by setting Publish Directory = `docs`.)*

### Option C: Deploy on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io) and click **New app**.
2. Select your repository, branch `main`, and Main file path: **`streamlit_app.py`**.
3. Click **Deploy** — no secrets or environment variables required.
