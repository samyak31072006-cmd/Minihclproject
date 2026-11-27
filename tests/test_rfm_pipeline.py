"""Automated test suite covering all PDF Key Test Cases, reconciliation, and deployment readiness."""

from __future__ import annotations

import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest

import pandas as pd

from src.rfm_pipeline import (
    CANONICAL_SEGMENTS,
    PROJECT_ROOT,
    assign_rfm_segment,
    build_segment_summary,
    clean_transactions,
    compute_rfm_python,
    run_full_pipeline,
    sql_ntile_buckets,
)


class TestCustomerRFMPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.results = run_full_pipeline()
        cls.fact_df = cls.results["fact_df"]
        cls.rfm_df = cls.results["rfm_df"]
        cls.sql_rfm_df = cls.results["sql_rfm_df"]
        cls.summary_df = cls.results["segment_summary_df"]
        cls.verification_df = cls.results["verification_df"]
        cls.audit = cls.results["audit"]

    def test_single_order_customers_handled(self) -> None:
        single_orders = self.rfm_df[self.rfm_df["Frequency"] == 1]
        self.assertGreater(len(single_orders), 50)
        self.assertTrue((single_orders["F_Score"] == 1).all())
        self.assertTrue((single_orders["TenureDays"] == 0).all())

    def test_refunds_and_full_refund_quarantine(self) -> None:
        # Partial refunds reduce Monetary below GrossSpend
        refunded = self.rfm_df[self.rfm_df["RefundCount"] > 0]
        self.assertGreater(len(refunded), 20)
        self.assertTrue((refunded["Monetary"] < refunded["GrossSpend"]).all())

        # Full-refund customers (net <= 0) must be quarantined and excluded from active RFM
        self.assertEqual(self.audit.refund_only_customers_quarantined, 3)
        for q_cid in ["C99001", "C99002", "C99003"]:
            self.assertNotIn(q_cid, set(self.rfm_df["CustomerID"]))

    def test_score_ties_deterministic_parity(self) -> None:
        # C10001..C10006 share RecencyDays=12, Frequency=1, Monetary=100.00
        tied_subset = self.rfm_df[self.rfm_df["CustomerID"].isin([f"C1000{i}" for i in range(1, 7)])]
        self.assertEqual(len(tied_subset), 6)
        self.assertEqual(tied_subset["Monetary"].nunique(), 1)
        self.assertEqual(tied_subset["Frequency"].nunique(), 1)

        # Verify SQLite and Python assign identical R, F, M scores even on ties
        merged = self.rfm_df.merge(self.sql_rfm_df, on="CustomerID", suffixes=("_py", "_sql"))
        self.assertTrue((merged["R_Score_py"] == merged["R_Score_sql"]).all())
        self.assertTrue((merged["F_Score_py"] == merged["F_Score_sql"]).all())
        self.assertTrue((merged["M_Score_py"] == merged["M_Score_sql"]).all())
        self.assertTrue((merged["Segment_py"] == merged["Segment_sql"]).all())

    def test_empty_segments_preserved_gracefully(self) -> None:
        # Filter to single segment so the other 6 segments are empty
        only_champions = self.rfm_df[self.rfm_df["Segment"] == "Champions"]
        summary = build_segment_summary(only_champions)
        self.assertEqual(len(summary), len(CANONICAL_SEGMENTS))
        empty_rows = summary[summary["Segment"] != "Champions"]
        self.assertTrue((empty_rows["CustomerCount"] == 0).all())
        self.assertTrue((empty_rows["TotalRevenue"] == 0.0).all())

        # Also test completely empty DataFrame
        empty_summary = build_segment_summary(self.rfm_df.iloc[0:0])
        self.assertEqual(len(empty_summary), len(CANONICAL_SEGMENTS))
        self.assertEqual(int(empty_summary["CustomerCount"].sum()), 0)

    def test_minimum_four_populated_segments_and_complete_coverage(self) -> None:
        populated = self.summary_df[self.summary_df["CustomerCount"] > 0]
        self.assertGreaterEqual(len(populated), 4)
        self.assertEqual(len(populated), 7)
        self.assertEqual(int(self.summary_df["CustomerCount"].sum()), len(self.rfm_df))

        # Mathematical completeness of assign_rfm_segment across all 125 (R,F,M) cells
        for r in range(1, 6):
            for f in range(1, 6):
                for m in range(1, 6):
                    seg = assign_rfm_segment(r, f, m)
                    self.assertIn(seg, CANONICAL_SEGMENTS)

    def test_20_customer_hand_check_passes(self) -> None:
        self.assertEqual(len(self.verification_df), 20)
        self.assertTrue((self.verification_df["Verification_Status"] == "PASS").all())

    def test_financial_and_sqlite_reconciliation(self) -> None:
        fact_net = round(float(self.fact_df["LineTotal"].sum()), 2)
        rfm_net = round(float(self.rfm_df["Monetary"].sum()), 2)
        summary_net = round(float(self.summary_df["TotalRevenue"].sum()), 2)
        self.assertAlmostEqual(fact_net, rfm_net, places=2)
        self.assertAlmostEqual(rfm_net, summary_net, places=2)

        db_path = PROJECT_ROOT / "data" / "processed" / "rfm_analytics.db"
        self.assertTrue(db_path.exists())
        with sqlite3.connect(db_path) as conn:
            sql_total = conn.execute("SELECT ROUND(SUM(Monetary), 2) FROM agg_customer_rfm_sql").fetchone()[0]
        self.assertAlmostEqual(rfm_net, float(sql_total), places=2)

    def test_cleaning_edge_cases_unit(self) -> None:
        raw = pd.DataFrame(
            [
                {
                    "InvoiceNo": "INV1",
                    "StockCode": "S1",
                    "Description": "Item",
                    "Category": "Cat",
                    "Quantity": 2,
                    "InvoiceDate": "01/05/2025 10:30",
                    "UnitPrice": 10.0,
                    "CustomerID": "C1",
                    "Country": "  usa ",
                    "Channel": "Web Store",
                },
                {
                    "InvoiceNo": "INV1",
                    "StockCode": "S1",
                    "Description": "Item",
                    "Category": "Cat",
                    "Quantity": 2,
                    "InvoiceDate": "01/05/2025 10:30",
                    "UnitPrice": 10.0,
                    "CustomerID": "C1",
                    "Country": "  usa ",
                    "Channel": "Web Store",
                },
                {
                    "InvoiceNo": "INV2",
                    "StockCode": "S1",
                    "Description": "Item",
                    "Category": "Cat",
                    "Quantity": 1,
                    "InvoiceDate": "2025-05-02 11:00:00",
                    "UnitPrice": 15.0,
                    "CustomerID": "",
                    "Country": "UK",
                    "Channel": "Web Store",
                },
                {
                    "InvoiceNo": "INV3",
                    "StockCode": "S1",
                    "Description": "Item",
                    "Category": "Cat",
                    "Quantity": 1,
                    "InvoiceDate": "2025-05-02 11:00:00",
                    "UnitPrice": -5.0,
                    "CustomerID": "C1",
                    "Country": "UK",
                    "Channel": "Web Store",
                },
            ]
        )
        cleaned, audit, _ = clean_transactions(raw)
        self.assertEqual(len(cleaned), 1)
        self.assertEqual(audit.exact_duplicates_removed, 1)
        self.assertEqual(audit.missing_customer_id_rows, 1)
        self.assertEqual(audit.non_positive_unit_price_rows, 1)
        self.assertEqual(cleaned.iloc[0]["Country"], "United States")

    def test_ntile_bucket_distribution(self) -> None:
        self.assertEqual(sql_ntile_buckets(7, 5).tolist(), [1, 1, 2, 2, 3, 4, 5])
        self.assertEqual(len(sql_ntile_buckets(0, 5)), 0)

    def test_deployment_and_git_push_readiness(self) -> None:
        # Ensure streamlit_app.py compiles cleanly with no syntax errors
        app_path = PROJECT_ROOT / "streamlit_app.py"
        compile_res = subprocess.run(
            [sys.executable, "-m", "py_compile", str(app_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(compile_res.returncode, 0, compile_res.stderr)

        # Ensure static dashboard exists and contains valid embedded JSON
        html_path = PROJECT_ROOT / "docs" / "index.html"
        self.assertTrue(html_path.exists())
        html_text = html_path.read_text(encoding="utf-8")
        self.assertIn("Plotly.newPlot", html_text)

        # Ensure no file in repo exceeds GitHub's 50 MB warning / 100 MB limit
        for file_path in PROJECT_ROOT.rglob("*"):
            if file_path.is_file() and ".git" not in file_path.parts:
                size_mb = file_path.stat().st_size / (1024 * 1024)
                self.assertLess(size_mb, 25.0, f"File too large for clean git push: {file_path}")

        # Ensure dashboard payload JSON is valid
        payload = json.loads((PROJECT_ROOT / "data" / "processed" / "dashboard_payload.json").read_text())
        self.assertEqual(len(payload["customers"]), len(self.rfm_df))


if __name__ == "__main__":
    unittest.main(verbosity=2)
