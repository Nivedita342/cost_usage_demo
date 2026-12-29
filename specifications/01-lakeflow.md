# Lakeflow — Cost & Usage Data Pipeline (Medallion Architecture)

> **Simple-demo contract.** One self-contained data-generation script produces all tables needed for the Cost & Usage Observability solution. There is **no SDP** in this build — the script creates raw, silver, and gold layers inline. The downstream dashboard and Genie agent read from the gold tables. Talking track: *"in production this would be Lakeflow Connect reading real system tables with SDP shaping them; here the data-gen simulates the full medallion so the demo lands in minutes."*

---

## Shared Context (from README + Source Brief)

**Protagonist**: Elena Ruiz, VP of Finance at MetaAnalytix

**The Catalyst**: DBU spend peaked at **3.5x monthly budget** ($4.2M vs $1.2M) **3 weeks ago**

**The Discovery**: "Project X" tag accounts for **68% of excess spend**, driven by AI/BI warehouse usage and Model Serving jobs

**The Impact**: Budget re-allocation + auto cap-spend policy averts **$1.6M in overspend**

### Key Numbers (must appear in dashboard)

| Metric | Value |
|--------|-------|
| Monthly Budget | $1.2M DBU-equivalent |
| Peak Spend (3 weeks ago) | $4.2M |
| Peak DBU Overrun | 285% above allocation |
| "Project X" Tag Share of Excess | 68% |
| AI/BI Warehouse Cost (Project X) | $1.8M |
| Model Serving Cost (Project X) | $720K |
| Overspend Averted | $1.6M |

### Time Anchors

- **`NOW`** = `datetime.now()` (rolling window, "today" is yesterday in real deployment)
- **`SPIKE_PEAK`** = `NOW - 21 days` (3 weeks ago, the peak moment)
- **`SPIKE_START`** = `NOW - 35 days` (~5 weeks ago, when overspend began)
- **`DECAY_START`** = `NOW - 14 days` (2 weeks ago, when controls took effect)
- **`REPORTING_WINDOW`** = `NOW - 90 days` to `NOW` (90-day view for quarterly analysis)

### Tag Governance

Default tracked tags for cost attribution:
- `cost-center` — Finance org code (CC-001, CC-002, etc.)
- `project` — Initiative name (Project X, Platform, Core, etc.)
- `team` — Organizational team (AI-ML, Engineering, Analytics, etc.)
- `environment` — dev, staging, prod

**Untagged spend** must be flagged in the tag coverage report (default entity: `UNTAGGED` or `null`).

---

## A. Data Generation Overview

One self-contained, idempotent Python script produces:

1. **Bronze layer** — Simulated `system.billing`, `system.query.history`, `system.compute.usage`, `system.access.audit` tables (read-only views in real deployment; here generated synthetically)
2. **Silver layer** — Cleaned consumption facts with feature attribution, user/group resolution, tag denormalization
3. **Gold layer** — Curated marts for each of the 9 capabilities:
   - `gold_cost_daily` — Daily cost by feature/warehouse
   - `gold_usage_trends` — DBU trends by compute type
   - `gold_user_attribution` — Per-user cost breakdown
   - `gold_feature_attribution` — User × Feature matrix
   - `gold_group_rollup` — Group-level aggregations
   - `gold_allocations` — Budget allocations + variance
   - `gold_tag_monitoring` — Tag-wise spend + coverage

Every table carries Unity Catalog COMMENT metadata for Genie semantics.

---

## B. Raw Tables (Bronze — Simulated System Tables)

### `raw_billing_line_items` (~100K rows, 90-day window)

Simulates `system.billing.line_items` with realistic billing data.

| Column | Type | Description |
|--------|------|-------------|
| `bill_line_item_id` | STRING | Unique ID (BLI-YYYYMMDD-NNNNNN) |
| `usage_date` | DATE | Date of usage |
| `product_id` | STRING | Databricks product (DBU-hours, Serverless, SQL, etc.) |
| `feature_type` | STRING | Feature classification (sql_warehouse, jobs_cluster, serverless_compute, model_serving, genie_agent, ai_bi_dashboard) |
| `usage_type` | STRING | DBU type (compute, data_transfer, storage, etc.) |
| `workspace_id` | STRING | Workspace identifier |
| `cluster_id` | STRING | Cluster/workspace ID (nullable for SQL) |
| `cluster_name` | STRING | Human-readable resource name |
| `activity_type` | STRING | Activity (query, job, notebook, serving, etc.) |
| `cost_in_dollars` | DOUBLE | Line-item cost in USD |
| `dbu_consumed` | DOUBLE | DBU units consumed |
| `dbu_price` | DOUBLE | Price per DBU |
| `currency` | STRING | Currency code (USD) |
| `product_name` | STRING | Display product name |
| `memo` | STRING | Optional billing memo |

**Tags denormalized here for downstream joins:**
- `tag_cost_center`
- `tag_project`
- `tag_team`
- `tag_environment`

**Data distribution rules:**
- Normal daily cost: ~$40K/day (~$1.2M/month baseline)
- Spike period (SPIKE_START to DECAY_START): 3.5x multiplier = ~$140K/day
- Peak at SPIKE_PEAK: $140K+ day
- Decay period: gradual return to $50K/day by NOW
- Feature mix: SQL 45%, Jobs/Clusters 30%, Serverless 10%, Model Serving 10%, Genie/AI/BI 5%
- **Project X tag**: 68% of spike excess (~$68K/day of the extra $100K)

### `raw_query_history` (~500K rows, 90-day window)

Simulates `system.query.history` for query-level attribution.

| Column | Type | Description |
|--------|------|-------------|
| `query_id` | STRING | Unique query ID (QRY-NNNNNNNN) |
| `usage_date` | DATE | Execution date |
| `user_email` | STRING | Query author (user@domain.com) |
| `user_first_name` | STRING | First name for display |
| `user_last_name` | STRING | Last name for display |
| `group_name` | STRING | UC/Account group (Engineering, Data Science, etc.) |
| `warehouse_id` | STRING | SQL warehouse ID |
| `warehouse_name` | STRING | SQL warehouse name |
| `feature_type` | STRING | Feature (ai_bi_query, notebook_sql, service_query) |
| `query_text` | STRING | Truncated query text (first 500 chars) |
| `query_duration_ms` | BIGINT | Execution time in ms |
| `bytes_processed` | BIGINT | Bytes scanned |
| `result_rows` | BIGINT | Rows returned |
| `cost_in_dollars` | DOUBLE | Computed query cost |
| `dbu_consumed` | DOUBLE | Query DBU cost |
| `tag_project` | STRING | Project tag from query metadata |
| `tag_cost_center` | STRING | Cost center tag |

**Key distributions:**
- ~5,000 queries/day baseline → ~8,000 during spike
- Top 5 users account for 60% of query volume during spike
- AI/ML team (Data Science group) dominates spike users
- Query duration: 80% < 10s, 15% 10s-1min, 5% > 1min
- AI/BI dashboard queries shorter (median 5s), ad-hoc longer (median 45s)

### `raw_compute_usage` (~50K rows, 90-day window)

Simulates `system.compute.usage` for compute-level attribution.

| Column | Type | Description |
|--------|------|-------------|
| `usage_record_id` | STRING | Unique record ID (CPU-NNNNNNNN) |
| `usage_date` | DATE | Usage date |
| `cluster_id` | STRING | Cluster/resource ID |
| `cluster_name` | STRING | Resource name |
| `compute_type` | STRING | Type (sql_warehouse, jobs_cluster, all_purpose, serverless, model_serving) |
| `cloud_service_type` | STRING | AWS/Azure/GCP service type |
| `dbu_consumed` | DOUBLE | DBUs consumed |
| `cost_in_dollars` | DOUBLE | Cost in USD |
| `start_time` | TIMESTAMP | Usage window start |
| `end_time` | TIMESTAMP | Usage window end |
| `user_email` | STRING | Cluster owner/activator |
| `group_name` | STRING | Owner group |
| `tag_project` | STRING | Project tag |
| `tag_team` | STRING | Team tag |
| `tag_environment` | STRING | Environment tag |

**Key distributions:**
- SQL warehouses: 50% of compute DBUs
- Jobs clusters: 25%
- Serverless: 15%
- Model Serving: 10%
- **During spike**: Model Serving jumps from 10% to 25% of compute (the "Project X" anomaly)

### `raw_audit_log` (~200K rows, 90-day window)

Simulates `system.access.audit` for activity tracking.

| Column | Type | Description |
|--------|------|-------------|
| `audit_id` | STRING | Unique audit ID (AUD-NNNNNNNN) |
| `timestamp` | TIMESTAMP | Event timestamp |
| `usage_date` | DATE | Event date (derived) |
| `user_email` | STRING | Actor email |
| `group_name` | STRING | Actor group |
| `ip_address` | STRING | Source IP |
| `action_name` | STRING | API action (db.sql.execute, db.jobs.run, etc.) |
| `service_name` | STRING | Service (api, jobs, sql, etc.) |
| `entity_type` | STRING | Affected entity type |
| `entity_id` | STRING | Affected entity ID |
| `request_params` | STRING | JSON request params |
| `response_status` | STRING | success/failure |
| `feature_type` | STRING | Derived feature classification |

---

## C. Silver Tables (Cleaned + Enriched Facts)

### `silver_consumption_daily`

Daily aggregation of all billing + compute consumption.

| Column | Type | Description |
|--------|------|-------------|
| `usage_date` | DATE | Primary grain |
| `feature_type` | STRING | Feature classification |
| `cluster_id` | STRING | Resource ID (nullable for SQL) |
| `cluster_name` | STRING | Resource name |
| `total_cost_dollars` | DOUBLE | Daily cost |
| `total_dbu_consumed` | DOUBLE | Daily DBUs |
| `query_count` | BIGINT | Queries that day |
| `avg_query_duration_ms` | DOUBLE | Avg query time |
| `tag_cost_center` | STRING | Cost center |
| `tag_project` | STRING | Project |
| `tag_team` | STRING | Team |
| `tag_environment` | STRING | Environment |
| `is_untagged` | BOOLEAN | True if all tags null |

**Derived columns:**
- `spike_multiplier` = `total_cost_dollars / baseline_daily_cost` (baseline = 90-day median)
- `vs_baseline_variance_pct` = percentage above/baseline

### `silver_user_daily`

Per-user daily consumption summary.

| Column | Type | Description |
|--------|------|-------------|
| `usage_date` | DATE | Grain |
| `user_email` | STRING | User ID |
| `user_full_name` | STRING | Display name |
| `group_name` | STRING | Primary group |
| `query_count` | BIGINT | Queries that day |
| `total_query_duration_ms` | BIGINT | Total query time |
| `total_cost_dollars` | DOUBLE | User's daily cost |
| `total_dbu_consumed` | DOUBLE | User's DBUs |
| `feature_breakdown` | STRING | JSON map: feature → cost |
| `tag_project` | STRING | Most-used project tag |
| `tag_cost_center` | STRING | Most-used cost center |

### `silver_feature_attribution`

Fine-grained feature attribution for drill-down.

| Column | Type | Description |
|--------|------|-------------|
| `usage_date` | DATE | Grain |
| `user_email` | STRING | User |
| `group_name` | STRING | Group |
| `feature_type` | STRING | Feature |
| `compute_type` | STRING | Compute type |
| `cost_dollars` | DOUBLE | Cost |
| `dbu_consumed` | DOUBLE | DBUs |
| `activity_count` | BIGINT | Queries/jobs/runs |
| `tag_project` | STRING | Project tag |
| `tag_team` | STRING | Team tag |

---

## D. Gold Tables (Curated Marts for 9 Capabilities)

### `gold_cost_daily` — Capability 1: Cost Monitoring

Daily cost by feature and warehouse for trend analysis.

```sql
SELECT 
    usage_date,
    feature_type,
    cluster_name AS warehouse_name,
    total_cost_dollars,
    total_dbu_consumed,
    tag_project,
    tag_cost_center,
    spike_multiplier,
    vs_baseline_variance_pct
FROM silver_consumption_daily
ORDER BY usage_date DESC, total_cost_dollars DESC
```

**Dashboard widgets**: Line chart of total cost, bar by feature, forecast-line with spike annotation.

### `gold_usage_trends` — Capability 2: Usage Observability

DBU consumption by compute type over time.

| Column | Type | Description |
|--------|------|-------------|
| `usage_date` | DATE | Grain |
| `compute_type` | STRING | SQL, Jobs, Serverless, Model Serving |
| `dbu_consumed` | DOUBLE | DBUs |
| `cost_dollars` | DOUBLE | Cost |
| `pct_of_total` | DOUBLE | % of daily total |
| `tag_project` | STRING | Project breakdown |

**Dashboard**: Stacked area chart (compute type over time), especially Model Serving during spike.

### `gold_user_attribution` — Capability 3: User-wise Observability

Per-user cost, queries, and patterns.

| Column | Type | Description |
|--------|------|-------------|
| `user_email` | STRING | User ID |
| `user_full_name` | STRING | Display name |
| `group_name` | STRING | Group |
| `total_cost_90d` | DOUBLE | 90-day total cost |
| `total_dbu_90d` | DOUBLE | 90-day DBUs |
| `query_count_90d` | BIGINT | 90-day queries |
| `avg_query_duration_ms` | DOUBLE | Avg query time |
| `dominant_feature` | STRING | Top feature by cost |
| `tag_project_primary` | STRING | Primary project tag |
| `spike_cost_dollars` | DOUBLE | Cost during spike period |
| `vs_baseline_pct` | DOUBLE | Variance vs baseline |

**Dashboard**: Top-N user bar chart, user scatter (cost vs queries), query pattern breakdown.

### `gold_feature_attribution` — Capability 4: User & Feature-wise Cost Attribution

User × Feature × Cost matrix for drill-down.

| Column | Type | Description |
|--------|------|-------------|
| `user_email` | STRING | User |
| `group_name` | STRING | Group |
| `feature_type` | STRING | Feature (AI/BI, Genie, Model Serving, Jobs, etc.) |
| `compute_type` | STRING | Compute type |
| `total_cost_dollars` | DOUBLE | Total cost |
| `total_dbu_consumed` | DOUBLE | Total DBUs |
| `activity_count` | BIGINT | Query/job count |
| `tag_project` | STRING | Project tag |
| `tag_team` | STRING | Team tag |
| `pct_of_user_cost` | DOUBLE | % of user's total |
| `pct_of_feature_cost` | DOUBLE | % of feature's total |

**Dashboard**: Heatmap (user × feature), sankey (user → feature → cost), attribute matrix.

### `gold_group_rollup` — Capability 5: Group-wise Observability

Group-level aggregations with feature breakdowns.

| Column | Type | Description |
|--------|------|-------------|
| `group_name` | STRING | Group ID |
| `member_count` | BIGINT | Users in group |
| `total_cost_90d` | DOUBLE | 90-day cost |
| `total_dbu_90d` | DOUBLE | 90-day DBUs |
| `query_count_90d` | BIGINT | 90-day queries |
| `cost_per_member` | DOUBLE | Per-member cost |
| `feature_breakdown_json` | STRING | JSON: feature → cost map |
| `top_feature` | STRING | Top feature by cost |
| `tag_project_primary` | STRING | Dominant project tag |
| `spike_cost_dollars` | DOUBLE | Cost during spike |
| `pct_of_total_cost` | DOUBLE | % of org cost |

**Dashboard**: Group rank bar chart, feature pie per group, top-spending group detail.

### `gold_allocations` — Capability 6: Allocated vs Consumed

Budget allocations + actuals + variance per user/group/tag.

First, the **`dbu_allocations` governing table** (source of truth):

| Column | Type | Description |
|--------|------|-------------|
| `allocation_id` | STRING | PK (ALLOC-NNNN) |
| `entity_type` | STRING | user, group, tag, project |
| `entity_name` | STRING | User email, group name, tag key:value |
| `metric` | STRING | DBU (default) |
| `allocated_value` | DOUBLE | Allocated DBUs per period |
| `period` | STRING | daily, weekly, monthly |
| `cost_center` | STRING | Cost center for finance tracking |
| `effective_date` | DATE | When allocation starts |
| `expiry_date` | DATE | When allocation ends (NULL = ongoing) |
| `created_by` | STRING | Creator email |
| `created_at` | TIMESTAMP | Creation time |
| `notes` | STRING | Allocation notes |

**`gold_allocations`** (derived with actuals):

| Column | Type | Description |
|--------|------|-------------|
| `entity_type` | STRING | user, group, tag |
| `entity_name` | STRING | Entity identifier |
| `allocated_dbu` | DOUBLE | Allocated from dbu_allocations |
| `consumed_dbu_30d` | DOUBLE | Actual consumption (30-day) |
| `consumed_dbu_7d` | DOUBLE | Actual (7-day) |
| `utilization_pct` | DOUBLE | consumed / allocated × 100 |
| `variance_dbu` | DOUBLE | allocated - consumed |
| `variance_pct` | DOUBLE | (allocated - consumed) / allocated × 100 |
| `status` | STRING | GREEN (<80%), YELLOW (80-100%), RED (>100%) |
| `alert_level` | STRING | NONE, WARNING, BREACH |
| `tag_project` | STRING | For tag-based rollups |
| `tag_cost_center` | STRING | For cost center rollups |

**Key metrics**:
- "Project X" group: Status RED, variance -285%, alert BREACH
- Top 3 breaching groups drive 80% of total overrun

### `gold_tag_monitoring` — Capability 8: Tag-wise Monitoring

Tag-level spend + coverage report.

| Column | Type | Description |
|--------|------|-------------|
| `tag_key` | STRING | Tag name (project, cost_center, team, environment) |
| `tag_value` | STRING | Tag value |
| `total_cost_30d` | DOUBLE | 30-day cost for tag |
| `total_dbu_30d` | DOUBLE | 30-day DBUs |
| `pct_of_total_cost` | DOUBLE | % of org cost |
| `cost_breakdown_json` | STRING | Feature breakdown JSON |
| `top_feature` | STRING | Top feature by cost |
| `top_group` | STRING | Top consuming group |
| `trend_7d` | DOUBLE | 7-day trend % change |
| `trend_30d` | DOUBLE | 30-day trend % change |
| `is_governed` | BOOLEAN | True if in governance policy |

**Coverage report view** (derived):
- `untagged_cost_30d` = cost where all tags null
- `tag_coverage_pct` = (total_cost - untagged_cost) / total_cost × 100
- `governed_tag_pct` = cost with governance tags / total cost

### `gold_time_series_aggregates` — Capability 9: Time Granularity

Pre-aggregated patterns for timeline selector views.

| Column | Type | Description |
|--------|------|-------------|
| `time_granularity` | STRING | day, week, month, quarter, year |
| `time_button` | DATE | Period button (2024-01-01 for week 1) |
| `feature_type` | STRING | Feature |
| `compute_type` | STRING | Compute type |
| `total_cost` | DOUBLE | Period cost |
| `total_dbu` | DOUBLE | Period DBUs |
| `query_count` | BIGINT | Queries |
| `avg_daily_cost` | DOUBLE | Avg cost per day in period |
| `min_cost` | DOUBLE | Min day/week cost |
| `max_cost` | DOUBLE | Max day/week cost |

---

## E. Data Shaping Rules

### Baseline vs Spike

- **Baseline daily cost**: $40K (median of days outside spike window)
- **Spike daily cost**: $140K (3.5x baseline)
- **Spike duration**: SPIKE_START (-35d) to DECAY_START (-14d), 21 days
- **Peak day**: SPIKE_PEAK (-21d) at $140K+  
- **Decay**: Linear decay from $140K to $50K over 14 days (-14d to NOW)

### Project X Tag Dominance

- **Project X share of spike excess**: 68% (i.e., of the $100K/day excess, ~$68K is Project X)
- **AI/BI warehouse cost (Project X)**: $1.8M total over spike period
- **Model Serving cost (Project X)**: $720K total over spike period
- **Model Serving during spike**: 25% of compute DBUs (vs 10% baseline)

### User Concentration

- **Top 5 users**: 60% of spike consumption
- **AI/ML team (Data Science group)**: 72% of spike, 21% Engineering, 7% Analytics
- **Users with >200% variance**: 8 total, all in Data Science group

### Tag Coverage

- **Governed tags coverage**: 75% of cost (has all 4 tags)
- **Partially tagged**: 15% (1-3 tags)
- **Untagged**: 10% (flagged in coverage report)

---

## F. Validation Queries

The build agent runs these after data generation; any failure halts the pipeline.

### Load-bearing (gate the story)

```sql
-- Spike, peak in past: peak ~3w ago at $140K, decay visible
SELECT usage_date, SUM(total_cost_dollars) 
FROM silver_consumption_daily 
WHERE usage_date >= DATE_SUB(NOW(), 42)
GROUP BY usage_date 
ORDER BY usage_date;
-- Expected: Peak around -21d, decay visible, baseline ~$40K

-- Project X accounts for 68% of spike excess
SELECT tag_project, SUM(total_cost_dollars)
FROM silver_consumption_daily
WHERE usage_date BETWEEN DATE_SUB(NOW(), 35) AND DATE_SUB(NOW(), 14)
GROUP BY tag_project;
-- Expected: Project X ~68% of sum where tag_project IS NOT NULL

-- Model Serving jumped to 25% during spike
SELECT feature_type, SUM(total_dbu_consumed) AS dbu,
       SUM(total_dbu_consumed) * 1.0 / (SELECT SUM(total_dbu_consumed) 
          FROM silver_consumption_daily 
          WHERE usage_date BETWEEN DATE_SUB(NOW(), 35) AND DATE_SUB(NOW(), 14)) AS pct
FROM silver_consumption_daily
WHERE usage_date BETWEEN DATE_SUB(NOW(), 35) AND DATE_SUB(NOW(), 14)
GROUP BY feature_type;
-- Expected: model_serving ~25%

-- Top 5 users account for 60% of spike
SELECT user_email, SUM(total_cost_dollars) AS cost
FROM silver_user_daily
WHERE usage_date BETWEEN DATE_SUB(NOW(), 35) AND DATE_SUB(NOW(), 14)
GROUP BY user_email
ORDER BY cost DESC
LIMIT 5;
-- Expected: Top 5 sum ~60% of total spike cost

-- Data Science group dominates: 72% of spike
SELECT group_name, SUM(total_cost_dollars) AS cost,
       SUM(total_cost_dollars) * 1.0 / (SELECT SUM(total_cost_dollars)
          FROM silver_group_rollup
          WHERE usage_date BETWEEN DATE_SUB(NOW(), 35) AND DATE_SUB(NOW(), 14)) AS pct
FROM silver_user_daily
WHERE usage_date BETWEEN DATE_SUB(NOW(), 35) AND DATE_SUB(NOW(), 14)
GROUP BY group_name;
-- Expected: Data Science ~72%

-- Tag coverage: untagged ~10%
SELECT 
  SUM(CASE WHEN is_untagged THEN total_cost_dollars ELSE 0 END) AS untagged_cost,
  SUM(total_cost_dollars) AS total_cost,
  SUM(CASE WHEN is_untagged THEN total_cost_dollars ELSE 0 END) * 100.0 / SUM(total_cost_dollars) AS pct_untagged
FROM silver_consumption_daily;
-- Expected: ~10%
```

### Smoke checks

- Total row counts: raw_billing ~100K, raw_query_history ~500K, raw_compute_usage ~50K
- All foreign keys resolve (user_email exists in user_daily, group_name in group_rollup)
- Tag values consistent across raw → silver → gold
- dbu_allocations has entries for at least: all top 5 users, top 3 groups, Project X tag
- Cost range: $0.01 minimum line item, no NULL costs in gold tables
- Date range: exactly 90 days from NOW - 90 to NOW

---

## G. Implementation Notes

**Script location**: `PROJECT/data_generation/generate_cost_usage_data.py`

**Runtime**: Pre-provisioned Databricks Connect venv (no new venv creation)

**Execution pattern**:
1. Generate bronze tables (4 raw system table simulations)
2. Transform to silver (cleaning, enrichment, denormalization)
3. Build gold marts (9 capability tables)
4. Create dbu_allocations governing table with sample allocations
5. Run validation queries
6. Write exit JSON with record counts and resolved spike dates

**Catalog/Schema**: `nivedita_workspace.demo_demo_project_8f1e6f` (from resources.json)

**Table tagging**: All tables tagged with `solution_builder = "8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0"`

---

## H. Downstream Consumer Mapping

| Gold Table | Dashboard Widgets | Genie Questions |
|------------|-------------------|-----------------|
| `gold_cost_daily` | Cost trend line, feature breakdown bar | "Show me cost by feature over time" |
| `gold_usage_trends` | Stacked area (compute type) | "How much DBU did we use for Model Serving?" |
| `gold_user_attribution` | Top users bar, user scatter | "Who are the top spenders this week?" |
| `gold_feature_attribution` | Heatmap, sankey | "Which feature does user X spend most on?" |
| `gold_group_rollup` | Group rank bar, feature pie | "Show group-level cost breakdown" |
| `gold_allocations` | Variance matrix, status badges | "Which groups are over budget?" |
| `gold_tag_monitoring` | Tag bar chart, coverage KPI | "What's our tag coverage rate?" |
| `gold_time_series_aggregates` | Timeline selector views | "Show weekly trend for Q4" |

---

**END OF SPECIFICATION**
