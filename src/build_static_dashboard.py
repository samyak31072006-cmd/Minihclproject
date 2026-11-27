"""Build a self-contained static interactive Plotly HTML dashboard at docs/index.html.

Because docs/index.html embeds the reconciled analytics payload and uses client-side
Plotly.js + pure JavaScript filtering, it runs locally in any browser and deploys
with zero server dependencies on GitHub Pages, Netlify, or Vercel.
"""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PAYLOAD_PATH = PROJECT_ROOT / "data" / "processed" / "dashboard_payload.json"
HTML_OUTPUT_PATH = PROJECT_ROOT / "docs" / "index.html"


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Customer RFM Segmentation — Executive Analytics Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {
      --bg: #0b1120;
      --card: #111827;
      --card-elevated: #1e293b;
      --border: #1f2937;
      --text: #f8fafc;
      --muted: #94a3b8;
      --accent: #3b82f6;
      --teal: #2dd4bf;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }
    header {
      background: linear-gradient(135deg, #090d16 0%, #172554 100%);
      color: #f8fafc;
      padding: 22px 28px;
      border-bottom: 1px solid #1e293b;
    }
    header h1 { margin: 0 0 6px; font-size: 1.55rem; font-weight: 700; }
    header p { margin: 0; color: #cbd5e1; font-size: 0.92rem; }
    .container { max-width: 1400px; margin: 0 auto; padding: 20px 24px 48px; }
    .filters {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 12px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
      margin-bottom: 18px;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
    }
    .filter-group label {
      display: block;
      font-size: 0.75rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      margin-bottom: 5px;
    }
    .filter-group select, .filter-group input {
      width: 100%;
      padding: 8px 10px;
      border: 1px solid #334155;
      border-radius: 8px;
      font-size: 0.9rem;
      background: #0f172a;
      color: var(--text);
    }
    .filter-group input::placeholder { color: #64748b; }
    .kpis {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }
    .kpi-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px 18px;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
    }
    .kpi-label { font-size: 0.78rem; color: var(--muted); font-weight: 600; text-transform: uppercase; }
    .kpi-value { font-size: 1.55rem; font-weight: 700; margin-top: 4px; color: #f8fafc; }
    .kpi-sub { font-size: 0.8rem; color: var(--teal); margin-top: 2px; }
    .tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
    .tab-btn {
      padding: 9px 16px;
      border: 1px solid #334155;
      background: var(--card);
      color: #cbd5e1;
      border-radius: 8px;
      font-weight: 600;
      font-size: 0.9rem;
      cursor: pointer;
      transition: background 0.15s ease, color 0.15s ease;
    }
    .tab-btn:hover { background: var(--card-elevated); color: #fff; }
    .tab-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }
    .grid-2 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(460px, 1fr));
      gap: 16px;
      margin-bottom: 16px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
      box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
      margin-bottom: 16px;
    }
    .card h3 { margin: 0 0 10px; font-size: 1rem; color: #f1f5f9; }
    .chart { width: 100%; height: 360px; }
    table { width: 100%; border-collapse: collapse; font-size: 0.86rem; color: #e2e8f0; }
    th, td { padding: 9px 10px; border-bottom: 1px solid #1e293b; text-align: left; }
    th { background: #0f172a; font-weight: 600; color: #94a3b8; position: sticky; top: 0; }
    tbody tr:hover { background: rgba(30, 41, 59, 0.55); }
    code { background: #1e293b; color: #93c5fd; padding: 2px 6px; border-radius: 4px; }
    .table-wrap { max-height: 410px; overflow: auto; }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.76rem;
      font-weight: 600;
      color: #fff;
    }
    .pass-pill {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(22, 163, 74, 0.2);
      color: #4ade80;
      border: 1px solid rgba(74, 222, 128, 0.35);
      font-weight: 700;
      font-size: 0.76rem;
    }
    @media (max-width: 640px) {
      .grid-2 { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <h1>Customer Segmentation using RFM — Executive Analytics</h1>
    <p id="meta-line">Loading snapshot & reconciliation metadata...</p>
  </header>

  <div class="container">
    <div class="filters">
      <div class="filter-group">
        <label for="f-segment">RFM Segment</label>
        <select id="f-segment"><option value="ALL">All Segments (7)</option></select>
      </div>
      <div class="filter-group">
        <label for="f-country">Country</label>
        <select id="f-country"><option value="ALL">All Countries</option></select>
      </div>
      <div class="filter-group">
        <label for="f-channel">Preferred Channel</label>
        <select id="f-channel"><option value="ALL">All Channels</option></select>
      </div>
      <div class="filter-group">
        <label for="f-buyer">Order Frequency</label>
        <select id="f-buyer">
          <option value="ALL">All Buyers</option>
          <option value="SINGLE">Single-Order Only (F = 1)</option>
          <option value="REPEAT">Repeat Buyers (F &gt;= 2)</option>
        </select>
      </div>
      <div class="filter-group">
        <label for="f-search">Search CustomerID</label>
        <input id="f-search" type="text" placeholder="e.g. C10001" />
      </div>
    </div>

    <div class="kpis">
      <div class="kpi-card">
        <div class="kpi-label">Active Customers</div>
        <div class="kpi-value" id="kpi-customers">-</div>
        <div class="kpi-sub" id="kpi-single-share">-</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Net Revenue (After Refunds)</div>
        <div class="kpi-value" id="kpi-revenue">-</div>
        <div class="kpi-sub" id="kpi-rev-share">-</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Avg Customer LTV</div>
        <div class="kpi-value" id="kpi-ltv">-</div>
        <div class="kpi-sub" id="kpi-aov">-</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Avg Recency (Days)</div>
        <div class="kpi-value" id="kpi-recency">-</div>
        <div class="kpi-sub" id="kpi-freq">-</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Repeat Buyer Rate</div>
        <div class="kpi-value" id="kpi-repeat">-</div>
        <div class="kpi-sub">Python == SQL NTILE(5) Verified</div>
      </div>
    </div>

    <div class="tabs">
      <button class="tab-btn active" data-tab="overview">Segment Overview</button>
      <button class="tab-btn" data-tab="rfm">RFM Matrix &amp; Explorer</button>
      <button class="tab-btn" data-tab="audit">Data Quality &amp; 20-Customer Audit</button>
    </div>

    <div id="tab-overview" class="tab-panel active">
      <div class="grid-2">
        <div class="card">
          <h3>Customer Share % vs Revenue Share % by Segment</h3>
          <div id="chart-share" class="chart"></div>
        </div>
        <div class="card">
          <h3>Net Revenue Distribution by RFM Segment</h3>
          <div id="chart-treemap" class="chart"></div>
        </div>
      </div>
      <div class="grid-2">
        <div class="card">
          <h3>Monthly Gross Sales Trend by Segment</h3>
          <div id="chart-monthly" class="chart"></div>
        </div>
        <div class="card">
          <h3>Net Revenue by Country</h3>
          <div id="chart-country" class="chart"></div>
        </div>
      </div>
      <div class="card">
        <h3>Segment KPI Summary</h3>
        <div class="table-wrap">
          <table id="tbl-segments">
            <thead>
              <tr>
                <th>Segment</th><th>Customers</th><th>Cust %</th><th>Net Revenue</th>
                <th>Rev %</th><th>Avg LTV</th><th>Avg Orders</th><th>Avg Recency</th><th>Recommended Action</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </div>

    <div id="tab-rfm" class="tab-panel">
      <div class="grid-2">
        <div class="card">
          <h3>R-Score vs F-Score Customer Density Matrix</h3>
          <div id="chart-heatmap" class="chart"></div>
        </div>
        <div class="card">
          <h3>Recency vs Net Monetary Spend (Size = Frequency)</h3>
          <div id="chart-scatter" class="chart"></div>
        </div>
      </div>
      <div class="card">
        <h3>Top Matching Customers (Showing up to 100 sorted by Net Spend)</h3>
        <div class="table-wrap">
          <table id="tbl-customers">
            <thead>
              <tr>
                <th>CustomerID</th><th>Segment</th><th>RFM Code</th><th>Country</th>
                <th>Channel</th><th>Recency (d)</th><th>Orders</th><th>Net Spend</th><th>AOV</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </div>

    <div id="tab-audit" class="tab-panel">
      <div class="card">
        <h3>Data Quality &amp; Financial Reconciliation Funnel</h3>
        <div id="audit-summary"></div>
      </div>
      <div class="card">
        <h3>20-Customer Independent Hand-Check Verification (Python == SQL NTILE(5) == Scalar)</h3>
        <div class="table-wrap">
          <table id="tbl-verify">
            <thead>
              <tr>
                <th>CustomerID</th><th>Recency (d)</th><th>Frequency</th><th>Net Monetary</th>
                <th>Python RFM</th><th>SQL RFM</th><th>Segment</th><th>Refund Adj.</th><th>Status</th>
              </tr>
            </thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </div>
  </div>

  <script id="rfm-data" type="application/json">__PAYLOAD_JSON__</script>
  <script>
    const DATA = JSON.parse(document.getElementById("rfm-data").textContent);
    const SEGMENTS = [
      "Champions", "Loyal Customers", "Potential Loyalists",
      "Need Attention", "At Risk", "Hibernating", "Lost"
    ];
    const SEG_COLORS = {
      "Champions": "#1d4ed8",
      "Loyal Customers": "#0d9488",
      "Potential Loyalists": "#16a34a",
      "Need Attention": "#d97706",
      "At Risk": "#ea580c",
      "Hibernating": "#64748b",
      "Lost": "#dc2626"
    };
    const SEG_DESC = Object.fromEntries(DATA.segment_summary.map(s => [s.Segment, s.RecommendedAction]));

    const fmtUSD = v => "$" + Number(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const fmtInt = v => Number(v).toLocaleString("en-US");

    document.getElementById("meta-line").textContent =
      `Snapshot Date: ${DATA.snapshot_date} | Active Cohort: ${fmtInt(DATA.audit.active_rfm_customers)} Customers | ` +
      `Net Revenue: ${fmtUSD(DATA.audit.rfm_net_monetary_total)} | Python & SQL NTILE(5) 100% Reconciled`;

    // Populate filter dropdowns
    const fSeg = document.getElementById("f-segment");
    SEGMENTS.forEach(s => fSeg.insertAdjacentHTML("beforeend", `<option value="${s}">${s}</option>`));

    const countries = [...new Set(DATA.customers.map(c => c.Country))].sort();
    const fCountry = document.getElementById("f-country");
    countries.forEach(c => fCountry.insertAdjacentHTML("beforeend", `<option value="${c}">${c}</option>`));

    const channels = [...new Set(DATA.customers.map(c => c.PreferredChannel))].sort();
    const fChannel = document.getElementById("f-channel");
    channels.forEach(c => fChannel.insertAdjacentHTML("beforeend", `<option value="${c}">${c}</option>`));

    // Tabs
    document.querySelectorAll(".tab-btn").forEach(btn => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
        document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
        btn.classList.add("active");
        document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
        window.dispatchEvent(new Event("resize"));
      });
    });

    function getFilteredCustomers() {
      const seg = fSeg.value;
      const cty = fCountry.value;
      const chn = fChannel.value;
      const buyer = document.getElementById("f-buyer").value;
      const q = document.getElementById("f-search").value.trim().toLowerCase();

      return DATA.customers.filter(c => {
        if (seg !== "ALL" && c.Segment !== seg) return false;
        if (cty !== "ALL" && c.Country !== cty) return false;
        if (chn !== "ALL" && c.PreferredChannel !== chn) return false;
        if (buyer === "SINGLE" && c.Frequency !== 1) return false;
        if (buyer === "REPEAT" && c.Frequency < 2) return false;
        if (q && !c.CustomerID.toLowerCase().includes(q)) return false;
        return true;
      });
    }

    function computeSummary(custs) {
      const totalC = custs.length;
      const totalR = custs.reduce((a, b) => a + b.Monetary, 0);
      return SEGMENTS.map(seg => {
        const sub = custs.filter(c => c.Segment === seg);
        const cnt = sub.length;
        const rev = sub.reduce((a, b) => a + b.Monetary, 0);
        return {
          Segment: seg,
          CustomerCount: cnt,
          CustomerSharePct: totalC ? (cnt / totalC * 100) : 0,
          TotalRevenue: rev,
          RevenueSharePct: totalR ? (rev / totalR * 100) : 0,
          AvgMonetary: cnt ? rev / cnt : 0,
          AvgFrequency: cnt ? sub.reduce((a, b) => a + b.Frequency, 0) / cnt : 0,
          AvgRecencyDays: cnt ? sub.reduce((a, b) => a + b.RecencyDays, 0) / cnt : 0,
          RecommendedAction: SEG_DESC[seg] || ""
        };
      });
    }

    function renderAll() {
      const custs = getFilteredCustomers();
      const summary = computeSummary(custs);
      const totalC = custs.length;
      const totalR = custs.reduce((a, b) => a + b.Monetary, 0);
      const singleC = custs.filter(c => c.Frequency === 1).length;
      const repeatC = custs.filter(c => c.Frequency >= 2).length;
      const totalOrders = custs.reduce((a, b) => a + b.Frequency, 0);

      document.getElementById("kpi-customers").textContent = fmtInt(totalC);
      document.getElementById("kpi-single-share").textContent =
        `${fmtInt(singleC)} single-order (${totalC ? (singleC / totalC * 100).toFixed(1) : "0.0"}%)`;
      document.getElementById("kpi-revenue").textContent = fmtUSD(totalR);
      document.getElementById("kpi-rev-share").textContent =
        `${DATA.audit.rfm_net_monetary_total ? (totalR / DATA.audit.rfm_net_monetary_total * 100).toFixed(1) : "0.0"}% of total cohort`;
      document.getElementById("kpi-ltv").textContent = totalC ? fmtUSD(totalR / totalC) : "$0.00";
      document.getElementById("kpi-aov").textContent =
        `Avg Order Value: ${totalOrders ? fmtUSD(totalR / totalOrders) : "$0.00"}`;
      document.getElementById("kpi-recency").textContent =
        totalC ? (custs.reduce((a, b) => a + b.RecencyDays, 0) / totalC).toFixed(1) : "0.0";
      document.getElementById("kpi-freq").textContent =
        `Avg Orders: ${totalC ? (totalOrders / totalC).toFixed(2) : "0.00"}`;
      document.getElementById("kpi-repeat").textContent =
        `${totalC ? (repeatC / totalC * 100).toFixed(1) : "0.0"}%`;

      const darkBase = {
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",
        font: { color: "#e2e8f0" }
      };
      const darkAxis = { gridcolor: "#1e293b", zerolinecolor: "#334155" };

      // Chart 1: Customer vs Revenue Share
      Plotly.newPlot("chart-share", [
        {
          type: "bar", name: "Customer Share %",
          x: summary.map(s => s.Segment), y: summary.map(s => +s.CustomerSharePct.toFixed(2)),
          marker: { color: "#3b82f6" }
        },
        {
          type: "bar", name: "Revenue Share %",
          x: summary.map(s => s.Segment), y: summary.map(s => +s.RevenueSharePct.toFixed(2)),
          marker: { color: "#14b8a6" }
        }
      ], {
        ...darkBase,
        barmode: "group", margin: { t: 18, b: 65, l: 48, r: 16 },
        xaxis: { ...darkAxis },
        yaxis: { ...darkAxis, title: "Share (%)" }, legend: { orientation: "h", y: 1.12 }
      }, { responsive: true });

      // Chart 2: Treemap
      const nonEmpty = summary.filter(s => s.CustomerCount > 0);
      Plotly.newPlot("chart-treemap", nonEmpty.length ? [{
        type: "treemap",
        labels: nonEmpty.map(s => s.Segment),
        parents: nonEmpty.map(() => ""),
        values: nonEmpty.map(s => +s.TotalRevenue.toFixed(2)),
        textinfo: "label+value+percent entry",
        marker: { colors: nonEmpty.map(s => SEG_COLORS[s.Segment]), line: { color: "#0b1120", width: 1.5 } }
      }] : [], { ...darkBase, margin: { t: 10, b: 10, l: 10, r: 10 } }, { responsive: true });

      // Chart 3: Monthly Gross Sales Trend
      const activeSegs = fSeg.value === "ALL" ? SEGMENTS : [fSeg.value];
      const monthlyTraces = activeSegs.map(seg => {
        const pts = DATA.monthly_segment.filter(m => m.Segment === seg);
        return {
          type: "scatter", mode: "lines+markers", name: seg,
          x: pts.map(p => p.YearMonth), y: pts.map(p => p.GrossSales),
          line: { color: SEG_COLORS[seg], width: 2.2 }
        };
      });
      Plotly.newPlot("chart-monthly", monthlyTraces, {
        ...darkBase,
        margin: { t: 18, b: 50, l: 55, r: 16 },
        xaxis: { ...darkAxis },
        yaxis: { ...darkAxis, title: "Gross Sales ($)" },
        legend: { orientation: "h", y: -0.22 }
      }, { responsive: true });

      // Chart 4: Country Revenue
      const countryTotals = {};
      custs.forEach(c => { countryTotals[c.Country] = (countryTotals[c.Country] || 0) + c.Monetary; });
      const cPairs = Object.entries(countryTotals).sort((a, b) => b[1] - a[1]);
      Plotly.newPlot("chart-country", [{
        type: "bar", orientation: "h",
        y: cPairs.map(p => p[0]).reverse(),
        x: cPairs.map(p => +p[1].toFixed(2)).reverse(),
        marker: { color: "#3b82f6" }
      }], {
        ...darkBase,
        margin: { t: 14, b: 42, l: 115, r: 20 },
        xaxis: { ...darkAxis, title: "Net Revenue ($)" },
        yaxis: { ...darkAxis }
      }, { responsive: true });

      // Segment Summary Table
      const segTbody = document.querySelector("#tbl-segments tbody");
      segTbody.innerHTML = summary.map(s => `
        <tr>
          <td><span class="badge" style="background:${SEG_COLORS[s.Segment]}">${s.Segment}</span></td>
          <td>${fmtInt(s.CustomerCount)}</td>
          <td>${s.CustomerSharePct.toFixed(1)}%</td>
          <td>${fmtUSD(s.TotalRevenue)}</td>
          <td>${s.RevenueSharePct.toFixed(1)}%</td>
          <td>${fmtUSD(s.AvgMonetary)}</td>
          <td>${s.AvgFrequency.toFixed(2)}</td>
          <td>${s.AvgRecencyDays.toFixed(1)}d</td>
          <td>${s.RecommendedAction}</td>
        </tr>
      `).join("");

      // Chart 5: R vs F Heatmap
      const rLevels = [5, 4, 3, 2, 1];
      const fLevels = [1, 2, 3, 4, 5];
      const zMatrix = rLevels.map(r => fLevels.map(f => custs.filter(c => c.R_Score === r && c.F_Score === f).length));
      Plotly.newPlot("chart-heatmap", [{
        type: "heatmap",
        z: zMatrix, x: fLevels.map(f => "F=" + f), y: rLevels.map(r => "R=" + r),
        colorscale: "YlGnBu",
        text: zMatrix.map(row => row.map(String)),
        texttemplate: "%{text}"
      }], {
        ...darkBase,
        margin: { t: 18, b: 45, l: 55, r: 16 },
        xaxis: { title: "Frequency Score" }, yaxis: { title: "Recency Score", autorange: "reversed" }
      }, { responsive: true });

      // Chart 6: Scatter
      const scatterTraces = activeSegs.map(seg => {
        const sub = custs.filter(c => c.Segment === seg);
        return {
          type: "scatter", mode: "markers", name: seg,
          x: sub.map(c => c.RecencyDays), y: sub.map(c => c.Monetary),
          text: sub.map(c => `${c.CustomerID} (${c.Country}) | Orders: ${c.Frequency} | RFM: ${c.RFM_Code}`),
          marker: { color: SEG_COLORS[seg], size: sub.map(c => Math.min(24, 5 + c.Frequency * 1.3)), opacity: 0.78 }
        };
      }).filter(t => t.x.length > 0);
      Plotly.newPlot("chart-scatter", scatterTraces, {
        ...darkBase,
        margin: { t: 18, b: 48, l: 60, r: 16 },
        xaxis: { ...darkAxis, title: "Recency (Days Since Last Purchase)" },
        yaxis: { ...darkAxis, title: "Net Monetary Spend ($)" },
        legend: { orientation: "h", y: -0.22 }
      }, { responsive: true });

      // Customer Explorer Table (top 100)
      const custTbody = document.querySelector("#tbl-customers tbody");
      const topCusts = [...custs].sort((a, b) => b.Monetary - a.Monetary).slice(0, 100);
      custTbody.innerHTML = topCusts.map(c => `
        <tr>
          <td><strong>${c.CustomerID}</strong></td>
          <td><span class="badge" style="background:${SEG_COLORS[c.Segment]}">${c.Segment}</span></td>
          <td><code>${c.RFM_Code}</code></td>
          <td>${c.Country}</td>
          <td>${c.PreferredChannel}</td>
          <td>${c.RecencyDays}</td>
          <td>${c.Frequency}</td>
          <td>${fmtUSD(c.Monetary)}</td>
          <td>${fmtUSD(c.AvgOrderValue)}</td>
        </tr>
      `).join("");
    }

    // Populate Audit & 20-Customer Verification Tab once
    const a = DATA.audit;
    document.getElementById("audit-summary").innerHTML = `
      <table>
        <thead><tr><th>Pipeline Stage / Financial Check</th><th>Count / Amount</th><th>Audit Note</th></tr></thead>
        <tbody>
          <tr><td>Raw Input Rows</td><td>${fmtInt(a.raw_rows)}</td><td>Includes injected anomalies &amp; test edge cases</td></tr>
          <tr><td>Exact Duplicates Removed</td><td>-${fmtInt(a.exact_duplicates_removed)}</td><td>Exact duplicate line items removed</td></tr>
          <tr><td>Missing CustomerID Quarantined</td><td>-${fmtInt(a.missing_customer_id_rows)}</td><td>Guest checkouts excluded from customer-level RFM</td></tr>
          <tr><td>Non-Positive UnitPrice Quarantined</td><td>-${fmtInt(a.non_positive_unit_price_rows)}</td><td>Zero / negative unit prices excluded</td></tr>
          <tr><td>Clean Transaction Rows</td><td><strong>${fmtInt(a.clean_transaction_rows)}</strong></td><td>${fmtInt(a.positive_sale_lines_count)} sales + ${fmtInt(a.cancellation_lines_count)} refund lines</td></tr>
          <tr><td>Full-Refund Customers Quarantined</td><td>${fmtInt(a.refund_only_customers_quarantined)}</td><td>Net spend &lt;= $0 separated into quarantine report</td></tr>
          <tr><td>Gross Positive Sales</td><td>${fmtUSD(a.gross_sales_amount)}</td><td>Before cancellations</td></tr>
          <tr><td>Total Refunds / Cancellations</td><td>-${fmtUSD(a.refund_amount)}</td><td>InvoiceNo starting with 'C'</td></tr>
          <tr><td>Active RFM Net Revenue</td><td><strong>${fmtUSD(a.rfm_net_monetary_total)}</strong></td><td>Reconciles 100% with fact_transactions (${fmtUSD(a.net_sales_amount)})</td></tr>
        </tbody>
      </table>
    `;

    document.querySelector("#tbl-verify tbody").innerHTML = DATA.verification_20.map(r => `
      <tr>
        <td><strong>${r.CustomerID}</strong></td>
        <td>${r.Manual_RecencyDays}</td>
        <td>${r.Manual_Frequency}</td>
        <td>${fmtUSD(r.Manual_Monetary)}</td>
        <td><code>${r.Python_RFM_Code}</code></td>
        <td><code>${r.SQL_RFM_Code}</code></td>
        <td><span class="badge" style="background:${SEG_COLORS[r.Python_Segment]}">${r.Python_Segment}</span></td>
        <td>${r.Refund_Adjusted ? "Yes" : "No"}</td>
        <td><span class="pass-pill">${r.Verification_Status}</span></td>
      </tr>
    `).join("");

    ["f-segment", "f-country", "f-channel", "f-buyer"].forEach(id => {
      document.getElementById(id).addEventListener("change", renderAll);
    });
    document.getElementById("f-search").addEventListener("input", renderAll);

    renderAll();
  </script>
</body>
</html>
"""


def build_static_dashboard(
    payload_path: Path = PAYLOAD_PATH,
    output_path: Path = HTML_OUTPUT_PATH,
) -> Path:
    """Embed dashboard_payload.json into standalone HTML dashboard at docs/index.html."""
    payload_text = payload_path.read_text(encoding="utf-8")
    # Escape closing script tags defensively if any appear in descriptions
    safe_json = json.dumps(json.loads(payload_text)).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", safe_json)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


if __name__ == "__main__":
    out = build_static_dashboard()
    size_kb = out.stat().st_size / 1024
    print(f"Built static interactive dashboard at {out} ({size_kb:.1f} KB)")
