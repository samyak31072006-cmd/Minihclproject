"""Generate a clean, reproducible Jupyter Notebook at notebooks/rfm_analysis.ipynb."""

from __future__ import annotations

from pathlib import Path
import nbformat as nbf


PROJECT_ROOT = Path(__file__).resolve().parent.parent
NB_PATH = PROJECT_ROOT / "notebooks" / "rfm_analysis.ipynb"


def build_notebook(output_path: Path = NB_PATH) -> Path:
    nb = nbf.v4.new_notebook()
    cells = [
        nbf.v4.new_markdown_cell(
            "# Customer Segmentation using RFM (Recency, Frequency, Monetary)\n\n"
            "End-to-end exploratory data analysis, data quality auditing, Python vs SQL `NTILE(5)` parity verification, "
            "20-customer independent hand-check, and executive visualizations."
        ),
        nbf.v4.new_code_cell(
            "import json\n"
            "import sqlite3\n"
            "from pathlib import Path\n"
            "import sys\n\n"
            "import pandas as pd\n"
            "import plotly.express as px\n\n"
            "PROJECT_ROOT = Path('..').resolve()\n"
            "if str(PROJECT_ROOT) not in sys.path:\n"
            "    sys.path.insert(0, str(PROJECT_ROOT))\n\n"
            "from src.rfm_pipeline import run_full_pipeline\n\n"
            "results = run_full_pipeline()\n"
            "audit = results['audit']\n"
            "rfm_df = results['rfm_df']\n"
            "summary_df = results['segment_summary_df']\n"
            "verification_df = results['verification_df']\n"
            "print(f'Active RFM Customers: {len(rfm_df):,} | Net Revenue: ${audit.rfm_net_monetary_total:,.2f}')"
        ),
        nbf.v4.new_markdown_cell("## 1. Data Quality Audit & Cleaning Funnel"),
        nbf.v4.new_code_cell(
            "pd.DataFrame([audit.__dict__]).T.rename(columns={0: 'Value'})"
        ),
        nbf.v4.new_markdown_cell("## 2. RFM Segment Summary & Revenue Concentration"),
        nbf.v4.new_code_cell(
            "summary_df[['Segment', 'CustomerCount', 'CustomerSharePct', 'TotalRevenue', "
            "'RevenueSharePct', 'AvgMonetary', 'AvgFrequency', 'AvgRecencyDays']]"
        ),
        nbf.v4.new_code_cell(
            "fig = px.bar(\n"
            "    summary_df,\n"
            "    x='Segment',\n"
            "    y=['CustomerSharePct', 'RevenueSharePct'],\n"
            "    barmode='group',\n"
            "    title='Customer Share % vs Revenue Share % by RFM Segment'\n"
            ")\n"
            "fig.show()"
        ),
        nbf.v4.new_markdown_cell("## 3. SQLite `NTILE(5)` Parity & 20-Customer Hand-Check"),
        nbf.v4.new_code_cell(
            "with sqlite3.connect(PROJECT_ROOT / 'data' / 'processed' / 'rfm_analytics.db') as conn:\n"
            "    sql_summary = pd.read_sql_query(\n"
            "        'SELECT Segment, COUNT(*) AS Customers, ROUND(SUM(Monetary), 2) AS NetRevenue '\n"
            "        'FROM agg_customer_rfm_sql GROUP BY Segment ORDER BY NetRevenue DESC',\n"
            "        conn\n"
            "    )\n"
            "display(sql_summary)\n"
            "display(verification_df)"
        ),
    ]
    nb["cells"] = cells
    output_path.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, output_path)
    return output_path


if __name__ == "__main__":
    p = build_notebook()
    print(f"Created notebook at {p}")
