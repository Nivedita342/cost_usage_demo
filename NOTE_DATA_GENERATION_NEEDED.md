# Data Generation Required Before Dashboard & Genie Build

## Status: Manual SQL Execution Needed

The current auth profile (`DEFAULT`) does not have the required `sql` scopes to execute SQL queries via the Databricks CLI/SDK. 

**Option 1: Manual Execution (Recommended)**
1. Open Databricks workspace: https://dbc-a3dc51b6-3274.cloud.databricks.com
2. Navigate to **SQL Editor**
3. Select warehouse: `2900507eb0f16a78`
4. Copy and paste the contents of `data_generation/create_gold_tables.sql`
5. Execute each statement
6. Verify tables were created: `SELECT COUNT(*) FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_cost_daily;` (should return > 0)

## Tables to be Created

After running the SQL script, the following tables will exist:

| Table | Description | Expected Rows |
|-------|-------------|---------------|
| `gold_cost_daily` | Daily cost by feature/warehouse | ~90 rows |
| `gold_user_attribution` | Per-user cost breakdown | 11 users |
| `gold_group_rollup` | Group-level aggregations | 5 groups |
| `gold_feature_attribution` | User × Feature matrix | ~12 rows |
| `gold_allocations` | Budget allocations + variance | 7 entities |
| `gold_tag_monitoring` | Tag-wise spend tracking | 11 tags |
| `gold_time_series_aggregates` | Pre-aggregated time series | ~36 rows |

## Story Validation (Post-Execution)

Run these queries to verify the data matches the demo story:

```sql
-- Project X should be ~68% of tagged cost
SELECT tag_value, pct_of_total_cost 
FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_tag_monitoring 
WHERE tag_value = 'Project X';
-- Expected: ~68%

-- Data Science group should have highest cost
SELECT group_name, pct_of_total_cost 
FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_group_rollup 
ORDER BY pct_of_total_cost DESC;
-- Expected: Data Science ~72%

-- Check for RED status breaches
SELECT entity_name, status, utilization_pct 
FROM nivedita_workspace.demo_demo_project_8f1e6f.gold_allocations 
WHERE status = 'RED';
-- Expected: Data Science, Project X tag, and 2 top users
```

## Next Steps

After data is generated:
1. Mark this task as complete
2. Proceed to build the Databricks resources (Genie space + Dashboard)
3. Update `resources.json` with created resource IDs
