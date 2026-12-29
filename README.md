# Databricks Cost & Usage Observability Solution

## The Story

| Element | Details |
|---------|---------|
| **Company** | MetaAnalytix (demo client) |
| **Industry** | Multi-cloud Data & AI Services |
| **Protagonist** | Elena Ruiz, VP of Finance |
| **Challenge** | DBU spend peaked at **3.5x monthly budget** ($4.2M vs $1.2M) threatening quarterly profit targets |
| **Journey** | Elena uses the Cost & Usage dashboard to drill down by tag, identifies "Project X" (68% of excess), traces it to AI/BI warehouse usage and Model Serving jobs |
| **Resolution** | Elena commissions a Genie-powered assistant to draft a budget reallocation plan and auto "cap-spend" policy for identified warehouses |
| **Impact** | Single approval click persists policy in Unity Catalog, enables alerts, and **averts $1.6M in overspend** |
| **Value** | "Days → minutes" to detect, attribute, and control runaway Databricks costs across teams, tags, and features |

## Overview

The Databricks Cost & Usage Observability Solution is a **complete, packaged accelerator** that gives finance and engineering leaders full visibility into WHO spent what, on WHICH Databricks feature, at WHAT time granularity, and how it compares to allocated budgets—for users, groups, and tags.

Built entirely on Unity Catalog system tables (`system.billing*`, `system.query.history`, `system.access.audit`, `system.compute*`), this solution delivers nine core capabilities in a unified platform:

1. **Cost Monitoring** — DBU and dollar cost by day/feature/warehouse
2. **Usage Observability** — DBU consumption trends by compute type and feature
3. **User-wise Observability** — per-user DBU usage, cost, query counts/durations
4. **User & Feature-wise Cost Attribution** — mapping AI/BI, Genie, Model Serving, Jobs, Notebooks, SQL warehouses
5. **Group-wise Observability** — rollup to UC/Account groups with feature breakdowns
6. **Allocated vs Consumed DBUs** — track against budgets per user/group
7. **Allocated vs Used Comparison Matrix** — variance % and status with drill-down
8. **Tag-wise Monitoring** — observability by custom/governed tags with coverage reports
9. **Multi-Granularity Timeline** — Daily/Weekly/Monthly/Quarterly/Yearly views

## Key Numbers

| Metric | Value |
|--------|-------|
| Monthly Budget | $1.2M DBU-equivalent |
| Peak Spend (3 weeks ago) | $4.2M (3.5x budget) |
| Excess Attributed to "Project X" | 68% of total overrun |
| Overspend Averted via Auto-Policy | $1.6M |
| Time to Root Cause | < 60 seconds dashboard drill-down |
| Budget Re-allocation Approval Time | Single-click |

## Demo Walkthrough

### 1. The Catalyst: Elena Sees the Overspend
- The CFO just flagged a **$3M variance** in the quarterly forecast
- Elena opens the **Cost & Usage Dashboard** in the Deployed Resources panel
- The KPI tile shows **total spend: $4.2M this month** (red alert, 3.5x budget)

### 2. Drill Down by Tag — Find the Smoking Gun
- Elena selects the **"Tag-wise Monitoring"** panel
- She filters by time: **Month-to-date**
- The bar chart reveals **"Project X" tag at 68% of excess spend**
- Clicking into Project X shows the breakdown: **AI/BI warehouse $1.8M, Model Serving $720K**

### 3. User & Group Attribution — Who's Responsible?
- Elena switches to **"User-wise Observability"** tab
- She sees the **top 5 spenders** → three data scientists in the AI/ML team dominate
- **"Group-wise"** view: Engineering (72%), Data Science (21%), Analytics (7%)
- The **Feature Attribution Matrix** shows Model Serving API endpoints accounting for 89% of GPU DBUs

### 4. Allocated vs Used — The Budget Breach Matrix
- Elena opens the **"Allocated vs Used Comparison Matrix"**
- It displays user/group/tag rows with:
  - **Allocated DBUs** (from `dbu_allocations` governing table)
  - **Used DBUs** (curated consumption fact)
  - **Variance %** (auto-calculated)
  - **Status** (green/yellow/red thresholds)
- "Project X" shows **+285% variance**, status: **RED**

### 5. Time Granularity — Trend the Spike
- Elena uses the **timeline selector** (Daily/Weekly/Monthly/Quarterly/Yearly)
- **Daily view**: spike began 22 days ago, peaked 3 weeks ago
- **Weekly view**: Week 3 shows 4.2x the baseline
- **Monthly view**: clear month-over-month growth (Nov → Dec triple)

### 6. Genie Assistant — Draft the Fix
- Elena opens the **Genie agent** (Cost Observability Copilot)
- She asks: *"Draft a budget reallocation plan and cap-spend policy for Project X warehouses"*
- Genie produces a **Unity Catalog policy artifact** with:
  - Warehouse compute limits (DBU/day caps)
  - Tag-based rule: cost-center tags must be present
  - Alert thresholds at 80%/95%/100% of allocation

### 7. Approval → Impact
- Elena clicks **Approve & Persist** (single approval)
- The policy is **written to UC governance layer**
- **Alerts enabled** → real-time notifications on threshold breach
- **Result**: $1.6M overspend averted for the quarter

## Products Showcased

| Product | Role in This Demo |
|---------|-------------------|
| **Unity Catalog** | Single source of truth for system tables, governance, tags, groups, and allocation tables |
| **Lakeflow Connect** | (Optional) Ingest external billing feeds if system tables are insufficient |
| **Synthetic Data Generation** | Populate realistic system table data for demo environments without real billing data |
| **AI/BI Dashboards** | Interactive cost/usage visuals with timeline selector and allocation matrix |
| **Genie** | Natural-language Copilot for investigation and policy drafting |
| **Genie Code** | Workshop mode for hands-on client adaptation |
| **Genie One** | Unified agent experience with tool integration |
| **Lakeflow Connect** | (Talking track) External data ingestion pattern when system tables are limited |

```json
{
  "capabilities": {
    "buildable": [
      "aibi-dashboards",
      "genie",
      "synthetic-data-gen"
    ],
    "talking_track": [
      "genie-code",
      "genie-one",
      "lakeflow-connect",
      "unity-catalog"
    ]
  },
  "resource_suffix": "8f1e6f",
  "created_resources": {}
}
```

## Architecture Summary

- **Medallion pipeline**: system tables (bronze) → curated fact tables (silver) → feature-attribution marts (gold)
- **Storage**: Delta Lake (Lakehouse) for curated layer — justifies scale, incremental processing, and UC integration
- **Partitioning**: `usage_date` (daily), `feature_type` (clustered)
- **Governance**: UC tags for cost-center/project/team/environment; `dbu_allocations` table as allocation source of truth
- **Incremental**: Pipeline uses watermarking and merge-on-write for daily ingestion

## Databricks Asset Bundle (DAB) Deployment

This project is packaged as a Databricks Asset Bundle for reproducible deployments.

### Deploy Commands

```bash
# 1. Deploy resource shells (schema, pipeline, dashboard, setup job)
databricks bundle deploy --var catalog=nivedita_workspace --var schema=demo_demo_project_8f1e6f --var warehouse_id=2900507eb0f16a78

# 2. Run the setup job (generate data → deploy Genie → export IDs)
databricks bundle run cost_usage_setup --var catalog=nivedita_workspace --var schema=demo_demo_project_8f1e6f --var warehouse_id=2900507eb0f16a78
```

### What Gets Created

- **Unity Catalog Schema**: `demo_demo_project_8f1e6f` with 7 gold tables
- **Pipeline**: `cost_usage_pipeline` (Spark Declarative Pipeline)
- **Dashboard**: `cost_usage_dashboard` (AI/BI Dashboard)
- **Genie Space**: "Cost Observability Copilot" for natural language queries

### Teardown

```bash
databricks bundle destroy --auto-approve
```

> To fully clean up UC resources: `DROP SCHEMA nivedita_workspace.demo_demo_project_8f1e6f CASCADE;`

**See `dab_instructions.md` for detailed deployment guide and troubleshooting.**

---

## Setup Guide (Manual Deployment)

### Prerequisites
- Databricks workspace with Unity Catalog enabled
- Access to `system.billing`, `system.query.history`, `system.access.audit`, `system.compute` tables
- Admin rights to create catalogs, schemas, and pipelines

### Step 1: Create the UC Schema
```sql
CREATE SCHEMA IF NOT EXISTS nivedita_workspace.demo_demo_project_8f1e6f;
```

### Step 2: Run the Data Pipeline
- The Lakeflow/SDP pipeline ingests and transforms system tables
- Deployed resource ID: `pipeline_id` (see Deployed Resources panel after build)

### Step 3: Configure Allocations
- Insert budget allocations into `nivedita_workspace.demo_demo_project_8f1e6f.dbu_allocations`
- Example:
```sql
INSERT INTO dbu_allocations (entity_type, entity_name, metric, allocated_value, period)
VALUES ('tag', 'Project X', 'DBUs', 50000, 'monthly');
```

### Step 4: Open the Dashboard
- Navigate to **Deployed Resources** panel in the app
- Click the AI/BI Dashboard link
- Select your time granularity and start exploring

### Step 5: Query Genie
- Open the Genie space (link in Deployed Resources)
- Ask natural-language questions: *"Show top spenders by group this week"*

## Tags & Coverage

The solution tracks these governed tags by default:
- `cost-center` — Finance org code
- `project` — Initiative or product line
- `team` — Organizational team
- `environment` — dev/staging/prod

**Tag Coverage Report** flags any spend without these tags, enabling governance enforcement.

---

*This accelerator is designed for production deployment. All assets are parameterized by catalog/schema and come with data quality alerts, budget threshold monitoring, and incrementally processing pipelines.*
