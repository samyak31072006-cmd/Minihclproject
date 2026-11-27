"""Generate static publication-ready PNG charts in reports/figures/ for README and reports."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.rfm_pipeline import PROCESSED_DIR, PROJECT_ROOT


FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"


def generate_all_charts(
    processed_dir: Path = PROCESSED_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> list[Path]:
    """Create 3 analytical PNG charts from processed RFM datasets."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    rfm_df = pd.read_csv(processed_dir / "rfm_customer_segments.csv")
    summary_df = pd.read_csv(processed_dir / "segment_summary.csv")

    created: list[Path] = []
    plt.rcParams.update({"figure.dpi": 140, "axes.edgecolor": "#CBD5E1"})

    # 1. Customer Share vs Revenue Share by Segment
    fig, ax = plt.subplots(figsize=(10, 5.2))
    x = np.arange(len(summary_df))
    width = 0.36
    ax.bar(x - width / 2, summary_df["CustomerSharePct"], width, label="Customer Share %", color="#2563EB")
    ax.bar(x + width / 2, summary_df["RevenueSharePct"], width, label="Revenue Share %", color="#0D9488")
    ax.set_xticks(x)
    ax.set_xticklabels(summary_df["Segment"], rotation=20, ha="right")
    ax.set_ylabel("Share (%)")
    ax.set_title("Customer Share % vs Net Revenue Share % by RFM Segment")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    p1 = figures_dir / "segment_customer_vs_revenue_share.png"
    fig.savefig(p1)
    plt.close(fig)
    created.append(p1)

    # 2. R-Score vs F-Score Density Heatmap
    pivot = (
        rfm_df.groupby(["R_Score", "F_Score"])["CustomerID"]
        .count()
        .unstack(fill_value=0)
        .reindex(index=[5, 4, 3, 2, 1], columns=[1, 2, 3, 4, 5], fill_value=0)
    )
    fig, ax = plt.subplots(figsize=(6.8, 5.4))
    im = ax.imshow(pivot.values, cmap="Blues")
    ax.set_xticks(range(5))
    ax.set_xticklabels([f"F={c}" for c in pivot.columns])
    ax.set_yticks(range(5))
    ax.set_yticklabels([f"R={r}" for r in pivot.index])
    ax.set_title("Customer Density Matrix (Recency Score vs Frequency Score)")
    for i in range(5):
        for j in range(5):
            val = int(pivot.values[i, j])
            color = "white" if val > pivot.values.max() * 0.55 else "#0F172A"
            ax.text(j, i, f"{val}", ha="center", va="center", color=color, fontweight="bold")
    fig.colorbar(im, ax=ax, label="Customers")
    fig.tight_layout()
    p2 = figures_dir / "rfm_heatmap.png"
    fig.savefig(p2)
    plt.close(fig)
    created.append(p2)

    # 3. Pareto Curve (Cumulative Customers % vs Cumulative Net Revenue %)
    sorted_m = rfm_df["Monetary"].sort_values(ascending=False).reset_index(drop=True)
    cum_cust_pct = (np.arange(1, len(sorted_m) + 1) / len(sorted_m)) * 100
    cum_rev_pct = (sorted_m.cumsum() / sorted_m.sum()) * 100
    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    ax.plot(cum_cust_pct, cum_rev_pct, color="#1D4ED8", linewidth=2.4, label="Actual Cumulative Revenue")
    ax.plot([0, 100], [0, 100], linestyle="--", color="#94A3B8", label="Uniform Equality Line")
    top20_rev = float(cum_rev_pct.iloc[int(0.2 * len(sorted_m)) - 1])
    ax.axvline(20, color="#EA580C", linestyle=":", linewidth=1.6)
    ax.scatter([20], [top20_rev], color="#EA580C", zorder=5)
    ax.annotate(
        f"Top 20% = {top20_rev:.1f}% Revenue",
        xy=(20, top20_rev),
        xytext=(28, max(top20_rev - 10, 15)),
        arrowprops=dict(arrowstyle="->", color="#EA580C"),
        fontweight="bold",
        color="#EA580C",
    )
    ax.set_xlabel("Cumulative % of Customers (Sorted by Spend)")
    ax.set_ylabel("Cumulative % of Net Revenue")
    ax.set_title("Pareto Revenue Concentration Curve")
    ax.legend()
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    p3 = figures_dir / "pareto_revenue_curve.png"
    fig.savefig(p3)
    plt.close(fig)
    created.append(p3)

    return created


if __name__ == "__main__":
    paths = generate_all_charts()
    for path in paths:
        print(f"Generated {path}")
