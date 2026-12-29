# UC Governance — Tags, Permissions, and Data Quality

Tables and schemas defined in `01-lakeflow.md`. This spec covers Unity Catalog governance layer for the Cost & Usage Observability solution.

---

## A. Unity Catalog Schema Setup

**Catalog**: `nivedita_workspace` (shared workspace catalog)

**Schema**: `demo_demo_project_8f1e6f` (dedicated schema for this demo)

### Schema Properties

```sql
CREATE SCHEMA IF NOT EXISTS nivedita_workspace.demo_demo_project_8f1e6f
COMMENT 'Cost & Usage Observability solution - Medallion pipeline outputs for DBU cost, usage attribution, and budget monitoring';
```

### Table Tagging

All tables created by the pipeline are tagged with:

```sql
ALTER TABLE nivedita_workspace.demo_demo_project_8f1e6f.<table_name> 
SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');
```

**Tagged tables**:
- All `raw_*` bronze tables
- All `silver_*` silver tables  
- All `gold_*` gold marts
- `dbu_allocations` governing table

---

## B. Governed Tags for Cost Attribution

These tags are enforced on compute resources (clusters, warehouses) and tracked in the data pipeline:

| Tag Key | Description | Allowed Values | Required |
|---------|-------------|----------------|----------|
| `cost-center` | Finance org code | CC-001, CC-002, CC-003, etc. | Yes |
| `project` | Initiative/product line | Project X, Platform, Core, Analytics, etc. | Yes |
| `team` | Organizational team | AI-ML, Engineering, Analytics, Data Science | Yes |
| `environment` | Deployment environment | dev, staging, prod | Yes |

### Tag Enforcement Strategy

1. **Cluster/warehouse tags**: Applied at compute provisioning time (via Databricks Workspace Admin API or cluster policies)
2. **Query-level tags**: Inferred from user/workspace context if not explicitly set
3. **Null handling**: Untagged spend flows to `is_untagged = TRUE` in silver/gold layers
4. **Coverage reporting**: `gold_tag_monitoring` tracks tag coverage percentage

### Tag Coverage Policy

- **Target**: 90%+ tagged spend
- **Warning threshold**: 80% coverage
- **Alert threshold**: <70% coverage
- **Action**: Require tag on all new compute resources; clean up orphaned resources

---

## C. Access Control (RBAC)

### Roles

| Role | Members | Permissions |
|------|---------|-------------|
| `cost_analysts` | Finance team members | READ on all `gold_*` tables, Genie space access |
| `data_engineers` | Data engineering team | READ/WRITE on silver/gold, pipeline admin |
| `finance_admins` | VP Finance + Finance Ops | Full access, can modify `dbu_allocations` |
| `executives` | C-suite, VPs | READ on `gold_cost_daily`, `gold_group_rollup`, `gold_allocations` (aggregates only) |

### Grant Statements

```sql
-- Cost analysts can read all gold marts
GRANT SELECT ON SCHEMA nivedita_workspace.demo_demo_project_8f1e6f TO `cost_analysts`;

-- Data engineers can manage the pipeline tables
GRANT MODIFY ON SCHEMA nivedita_workspace.demo_demo_project_8f1e6f TO `data_engineers`;
GRANT CREATE TABLE ON SCHEMA nivedita_workspace.demo_demo_project_8f1e6f TO `data_engineers`;

-- Finance admins can alter allocations
GRANT MODIFY ON TABLE nivedita_workspace.demo_demo_project_8f1e6f.dbu_allocations TO `finance_admins`;

-- Executives get read-only on aggregates
GRANT SELECT ON TABLE nivedita_workspace.demo_demo_project_8f1e6f.gold_cost_daily TO `executives`;
GRANT SELECT ON TABLE nivedita_workspace.demo_demo_project_8f1e6f.gold_group_rollup TO `executives`;
GRANT SELECT ON TABLE nivedita_workspace.demo_demo_project_8f1e6f.gold_allocations TO `executives`;
```

### Row-Level Security (Optional, for multi-tenant scenarios)

If per-team cost isolation is needed:

```sql
-- Create a view that filters by user's team
CREATE VIEW nivedita_workspace.demo_demo_project_8f1e6f.vw_user_cost AS
SELECT * 
FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_user_attribution
WHERE tag_team = current_user_team();  -- Pseudo-function, implement via UDF or session context
```

---

## D. Data Quality Monitors

### Monitor: Cost Spike Detection

**Purpose**: Alert when daily cost exceeds 2x the rolling 30-day average.

**Configuration**:
- Table: `gold_cost_daily`
- Metric: `total_cost_dollars`
- Threshold: `2.0 * AVG(total_cost_dollars) OVER (ORDER BY usage_date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW)`
- Criticality: HIGH
- Notification: `finance-alerts@metaanalytix.com`

### Monitor: Budget Breach Alert

**Purpose**: Alert when any entity (user/group/tag) exceeds 100% of allocation.

**Configuration**:
- Table: `gold_allocations`
- Metric: `utilization_pct`
- Threshold: `> 100`
- Severity: CRITICAL (BREACH)
- Notification: `finance-admins@metaanalytix.com`, Slack channel `#budget-alerts`

### Monitor: Tag Coverage Drop

**Purpose**: Alert when tag coverage falls below 80%.

**Configuration**:
- Table: `gold_tag_monitoring` (coverage view)
- Metric: `tag_coverage_pct`
- Threshold: `< 80`
- Severity: WARNING
- Notification: `data-governance@metaanalytix.com`

### Monitor: Untagged Spend Growth

**Purpose**: Alert when untagged cost exceeds $50K in a 7-day window.

**Configuration**:
- Table: `gold_cost_daily`
- Metric: `SUM(total_cost_dollars) WHERE tag_project IS NULL AND tag_cost_center IS NULL`
- Window: Last 7 days
- Threshold: `> 50000`
- Severity: WARNING
- Notification: `finance-alerts@metaanalytix.com`

### Monitor: Model Serving Cost Surge

**Purpose**: Alert when Model Serving DBUs exceed 20% of total (baseline is 10%).

**Configuration**:
- Table: `gold_usage_trends`
- Metric: `pct_of_total` where `compute_type = 'model_serving'`
- Threshold: `> 20`
- Severity: HIGH
- Notification: `platform-team@metaanalytix.com`

---

## E. Data Quality Tests

### Test: No NULL Costs in Gold Tables

```sql
SELECT COUNT(*) AS null_cost_rows
FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_cost_daily
WHERE total_cost_dollars IS NULL;
-- Expected: 0
```

### Test: All Users Have Allocations

```sql
SELECT COUNT(*) AS users_without_allocation
FROM (
    SELECT DISTINCT user_email 
    FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_user_attribution
    EXCEPT
    SELECT entity_name 
    FROM nivedita_workspace.demo_demo_project_8f1e6f.dbu_allocations
    WHERE entity_type = 'user'
) t;
-- Expected: 0 (or warn if > 0)
```

### Test: Tag Values Match Governance Policy

```sql
SELECT tag_team, COUNT(*) AS row_count
FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_cost_daily
WHERE tag_team NOT IN ('AI-ML', 'Engineering', 'Analytics', 'Data Science', NULL)
GROUP BY tag_team;
-- Expected: 0 (all values in allowed list)
```

### Test: Spike Period Costs Are Elevated

```sql
SELECT 
    SUM(total_cost_dollars) AS spike_total,
    (SELECT SUM(total_cost_dollars) 
     FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_cost_daily 
     WHERE usage_date BETWEEN DATE_SUB(CURRENT_DATE(), 90) AND DATE_SUB(CURRENT_DATE(), 35)) AS baseline_total,
    SUM(total_cost_dollars) * 1.0 / (SELECT SUM(total_cost_dollars) 
     FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_cost_daily 
     WHERE usage_date BETWEEN DATE_SUB(CURRENT_DATE(), 90) AND DATE_SUB(CURRENT_DATE(), 35)) AS spike_ratio
FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_cost_daily
WHERE usage_date BETWEEN DATE_SUB(CURRENT_DATE(), 35) AND DATE_SUB(CURRENT_DATE(), 14);
-- Expected: spike_ratio ~ 3.5 (350% of baseline)
```

---

## F. Lineage Visibility

All tables carry automatic lineage in Unity Catalog:

1. **Bronze → Silver**: Data generation script creates silver from raw, visible via `DESCRIBE HISTORY`
2. **Silver → Gold**: CTAS queries build gold marts from silver, lineage traceable
3. **Dashboard → Gold**: Lakeview dashboard datasets show lineage to source tables
4. **Genie → Gold**: Genie space queries tracked in UC query history

### Lineage Query

```sql
-- View lineage for a gold table
SELECT *
FROM system_information.table_lineage
WHERE table_name = 'gold_cost_daily'
  AND catalog_name = 'nivedita_workspace'
  AND schema_name = 'demo_demo_project_8f1e6f';
```

---

## G. Audit Logging

All queries against cost tables are logged in `system.access.audit`:

- Who ran which query
- When (timestamp)
- What tables were accessed
- Result size (rows/bytes)

### Audit Query Examples

**Top users by query count**:
```sql
SELECT 
    user_name,
    COUNT(*) AS query_count,
    COUNT(DISTINCT table_name) AS tables_accessed
FROM system.access.audit
WHERE event_time >= DATE_SUB(CURRENT_DATE(), 30)
  AND table_name LIKE 'gold_%'
GROUP BY user_name
ORDER BY query_count DESC;
```

**Most queried tables**:
```sql
SELECT 
    table_name,
    COUNT(*) AS query_count,
    COUNT(DISTINCT user_name) AS unique_users
FROM system.access.audit
WHERE event_time >= DATE_SUB(CURRENT_DATE(), 30)
  AND table_name LIKE 'gold_%'
GROUP BY table_name
ORDER BY query_count DESC;
```

---

## H. Compliance & Export

### Quarterly Cost Report Export

Generate aggregate report for finance review:

```sql
CREATE OR REPLACE TABLE nivedita_workspace.demo_demo_project_8f1e6f.qtr_cost_report AS
SELECT 
    'Q4-2024' AS quarter,
    CURRENT_DATE() AS report_date,
    SUM(total_cost_dollars) AS total_cost,
    SUM(total_dbu_consumed) AS total_dbu,
    (SELECT COUNT(*) FROM gold_allocations WHERE status = 'RED') AS breaches,
    (SELECT AVG(utilization_pct) FROM gold_allocations) AS avg_utilization
FROM gold_cost_daily
WHERE usage_date BETWEEN '2024-10-01' AND '2024-12-31';
```

### Export to External Finance System (Optional)

Via Lakeflow Connect or Unity Catalog EXTERNAL TABLE:

```sql
CREATE OR REPLACE EXTERNAL TABLE nivedita_workspace.demo_demo_project_8f1e6f.external_cost_export
LOCATION 's3://metaanalytix-finance/copied/cost_export/'
AS SELECT * FROM gold_cost_daily WHERE usage_date >= DATE_SUB(CURRENT_DATE(), 90);
```

---

**END OF GOVERNANCE SPECIFICATION**
