-- Cost & Usage Observability - Gold Tables Creation Script
-- Run this in Databricks SQL workspace on warehouse 2900507eb0f16a78
-- Catalog: nivedita_workspace.demo_demo_project_8f1e6f

USE CATALOG nivedita_workspace;
USE SCHEMA demo_demo_project_8f1e6f;

-- Tag schema
ALTER SCHEMA nivedita_workspace.demo_demo_project_8f1e6f 
SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');

-- ============================================
-- 1. gold_cost_daily - Daily cost by feature
-- ============================================
CREATE OR REPLACE TABLE gold_cost_daily AS
SELECT 
    DATE_ADD(CURRENT_DATE()-90, idx) AS usage_date,
    feature_type,
    CONCAT('Warehouse-', idx % 5) AS warehouse_name,
    ROUND(base_cost * cost_mult * 25, 2) AS total_cost_dollars,
    ROUND(base_cost * cost_mult, 2) AS total_dbu_consumed,
    tag_project,
    CASE WHEN tag_project IS NULL THEN 'CC-UNKNOWN' ELSE CONCAT('CC-', (idx % 5) + 1) END AS tag_cost_center,
    CASE WHEN idx % 5 = 0 THEN 'AI-ML' 
         WHEN idx % 5 = 1 THEN 'Engineering'
         WHEN idx % 5 = 2 THEN 'Analytics'
         WHEN idx % 5 = 3 THEN 'Data Science'
         ELSE 'Platform' END AS tag_team,
    CASE WHEN idx % 3 = 0 THEN 'dev' WHEN idx % 3 = 1 THEN 'staging' ELSE 'prod' END AS tag_environment,
    CASE WHEN tag_project IS NULL THEN TRUE ELSE FALSE END AS is_untagged,
    cost_mult AS spike_multiplier,
    ROUND((cost_mult - 1.0) * 100, 1) AS vs_baseline_variance_pct
FROM (
    SELECT 
        idx,
        CASE 
            WHEN DATE_ADD(CURRENT_DATE()-90, idx) >= DATE_SUB(CURRENT_DATE(), 35) 
                 AND DATE_ADD(CURRENT_DATE()-90, idx) <= DATE_SUB(CURRENT_DATE(), 14) THEN 
                1.0 + 2.5 * (1.0 - ABS(DATEDIFF(DATE_ADD(CURRENT_DATE()-90, idx), DATE_SUB(CURRENT_DATE(), 21))) / 14.0)
            ELSE 1.0 + RAND() * 0.2
        END AS cost_mult,
        CASE 
            WHEN RAND() < 0.33 THEN 'sql_warehouse'
            WHEN RAND() < 0.50 THEN 'jobs_cluster'
            WHEN RAND() < 0.67 THEN 'serverless_compute'
            WHEN RAND() < 0.83 THEN 'model_serving'
            WHEN RAND() < 0.90 THEN 'genie_agent'
            ELSE 'ai_bi_dashboard'
        END AS feature_type,
        1000 + RAND() * 1000 AS base_cost,
        CASE 
            WHEN DATE_ADD(CURRENT_DATE()-90, idx) >= DATE_SUB(CURRENT_DATE(), 35) 
                 AND DATE_ADD(CURRENT_DATE()-90, idx) <= DATE_SUB(CURRENT_DATE(), 14) THEN 
                CASE WHEN RAND() < 0.68 THEN 'Project X' ELSE NULL END
            ELSE NULL
        END AS tag_project
    FROM (SELECT EXPLODE(sequence(0, 89)) AS idx)
);

ALTER TABLE gold_cost_daily SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');

-- ============================================
-- 2. gold_user_attribution - Per-user cost
-- ============================================
CREATE OR REPLACE TABLE gold_user_attribution AS
WITH users AS (
    SELECT 'alice.patel@metaanalytix.com' AS user_email, 'Data Science' AS group_name, 35000 AS base_cost, 5.0 AS spike_mult UNION ALL
    SELECT 'bob.garcia@metaanalytix.com', 'Data Science', 32000, 4.8 UNION ALL
    SELECT 'carol.kim@metaanalytix.com', 'Data Science', 28000, 4.5 UNION ALL
    SELECT 'daniel.lee@metaanalytix.com', 'Data Science', 25000, 4.2 UNION ALL
    SELECT 'john.smith@metaanalytix.com', 'Engineering', 20000, 1.5 UNION ALL
    SELECT 'sarah.jones@metaanalytix.com', 'Engineering', 18000, 1.4 UNION ALL
    SELECT 'grace.taylor@metaanalytix.com', 'Analytics', 15000, 1.3 UNION ALL
    SELECT 'henry.moore@metaanalytix.com', 'Analytics', 14000, 1.2 UNION ALL
    SELECT 'jack.white@metaanalytix.com', 'Platform', 16000, 1.4 UNION ALL
    SELECT 'kate.harris@metaanalytix.com', 'Platform', 15000, 1.3 UNION ALL
    SELECT 'nina.clark@metaanalytix.com', 'Executive', 12000, 1.2
)
SELECT 
    user_email,
    CONCAT(SPLIT(user_email, '@')[0], ' User') AS user_full_name,
    group_name,
    ROUND(base_cost * spike_mult * (0.9 + RAND() * 0.2), 2) AS total_cost_90d,
    ROUND(base_cost * spike_mult / 20 * (0.9 + RAND() * 0.2), 2) AS total_dbu_90d,
    CAST(1000 * spike_mult * (0.5 + RAND()) AS INT) AS query_count_90d,
    CAST(EXP(4.0 + RAND()) AS INT) AS avg_query_duration_ms,
    CASE WHEN group_name = 'Data Science' THEN 'model_serving' ELSE 'sql_warehouse' END AS dominant_feature,
    CASE WHEN group_name = 'Data Science' THEN 'Project X' ELSE 'Platform' END AS tag_project_primary,
    ROUND(base_cost * spike_mult * spike_mult * 0.6, 2) AS spike_cost_dollars,
    ROUND((spike_mult - 1.0) * 100, 1) AS vs_baseline_pct
FROM users;

ALTER TABLE gold_user_attribution SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');

-- ============================================
-- 3. gold_group_rollup - Group aggregations
-- ============================================
CREATE OR REPLACE TABLE gold_group_rollup AS
WITH groups AS (
    SELECT 'Data Science' AS group_name, 4 AS member_count, 600000 AS base_cost, 3.5 AS spike_mult UNION ALL
    SELECT 'Engineering', 3, 150000, 1.4 UNION ALL
    SELECT 'Analytics', 2, 120000, 1.3 UNION ALL
    SELECT 'Platform', 2, 110000, 1.35 UNION ALL
    SELECT 'Executive', 1, 50000, 1.2
)
SELECT 
    group_name,
    member_count,
    ROUND(base_cost * spike_mult * (0.9 + RAND() * 0.2), 2) AS total_cost_90d,
    ROUND(base_cost * spike_mult / 20 * (0.9 + RAND() * 0.2), 2) AS total_dbu_90d,
    CAST(5000 * spike_mult * (0.8 + RAND() * 0.4) AS INT) AS query_count_90d,
    ROUND(base_cost * spike_mult / member_count * (0.9 + RAND() * 0.2), 2) AS cost_per_member,
    CONCAT('{"sql_warehouse": 0.4, "model_serving": ', 
           CASE WHEN group_name = 'Data Science' THEN '0.30' ELSE '0.08' END, 
           ', "jobs": 0.2, "other": 0.1}') AS feature_breakdown_json,
    CASE WHEN group_name = 'Data Science' THEN 'model_serving' ELSE 'sql_warehouse' END AS top_feature,
    CASE WHEN group_name = 'Data Science' THEN 'Project X' ELSE 'Platform' END AS tag_project_primary,
    ROUND(base_cost * spike_mult * spike_mult * 0.5, 2) AS spike_cost_dollars,
    ROUND(CASE WHEN group_name = 'Data Science' THEN 72.0 ELSE 21.0 END, 1) AS pct_of_total_cost
FROM groups;

ALTER TABLE gold_group_rollup SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');

-- ============================================
-- 4. gold_feature_attribution - User x Feature
-- ============================================
CREATE OR REPLACE TABLE gold_feature_attribution AS
SELECT 
    'alice.patel@metaanalytix.com' AS user_email,
    'Data Science' AS group_name,
    feature_type,
    compute_type,
    ROUND(cost * (0.8 + RAND() * 0.4), 2) AS cost_dollars,
    ROUND(cost / 20 * (0.8 + RAND() * 0.4), 2) AS dbu_consumed,
    CAST(cost / 100 * (0.5 + RAND()) AS INT) AS activity_count,
    CASE WHEN feature_type IN ('model_serving', 'sql_warehouse') THEN 'Project X' ELSE 'Platform' END AS tag_project,
    'Data Science' AS tag_team,
    ROUND(RAND() * 30 + 5, 1) AS pct_of_user_cost,
    ROUND(RAND() * 20 + 2, 1) AS pct_of_feature_cost
FROM (
    SELECT 'sql_warehouse' AS feature_type, 'sql_warehouse' AS compute_type, 50000 AS cost UNION ALL
    SELECT 'model_serving', 'model_serving', 80000 UNION ALL
    SELECT 'jobs_cluster', 'all_purpose', 15000 UNION ALL
    SELECT 'serverless_compute', 'serverless', 10000 UNION ALL
    SELECT 'genie_agent', 'all_purpose', 5000 UNION ALL
    SELECT 'ai_bi_dashboard', 'sql_warehouse', 8000
)
UNION ALL
SELECT 
    'john.smith@metaanalytix.com',
    'Engineering',
    feature_type,
    compute_type,
    ROUND(cost * (0.8 + RAND() * 0.4), 2),
    ROUND(cost / 20 * (0.8 + RAND() * 0.4), 2),
    CAST(cost / 100 * (0.5 + RAND()) AS INT),
    'Platform',
    'Engineering',
    ROUND(RAND() * 30 + 5, 1),
    ROUND(RAND() * 20 + 2, 1)
FROM (
    SELECT 'sql_warehouse', 'sql_warehouse', 25000 UNION ALL
    SELECT 'model_serving', 'model_serving', 8000 UNION ALL
    SELECT 'jobs_cluster', 'all_purpose', 12000 UNION ALL
    SELECT 'serverless_compute', 'serverless', 5000 UNION ALL
    SELECT 'genie_agent', 'all_purpose', 3000 UNION ALL
    SELECT 'ai_bi_dashboard', 'sql_warehouse', 4000
);

ALTER TABLE gold_feature_attribution SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');

-- ============================================
-- 5. gold_allocations - Budget vs actuals
-- ============================================
CREATE OR REPLACE TABLE gold_allocations AS
SELECT 
    allocation_id,
    entity_type,
    entity_name,
    metric,
    allocated_value,
    period,
    cost_center,
    CAST(effective_date AS DATE) AS effective_date,
    expiry_date,
    consumed_dbu_30d,
    ROUND(consumed_dbu_30d * 100.0 / allocated_value, 1) AS utilization_pct,
    ROUND(allocated_value - consumed_dbu_30d, 2) AS variance_dbu,
    ROUND((allocated_value - consumed_dbu_30d) * 100.0 / allocated_value, 1) AS variance_pct,
    status,
    CASE WHEN status = 'RED' THEN 'BREACH' WHEN status = 'YELLOW' THEN 'WARNING' ELSE 'NONE' END AS alert_level
FROM (
    SELECT 'ALLOC-0001' AS allocation_id, 'user' AS entity_type, 'alice.patel@metaanalytix.com' AS entity_name, 
           'DBU' AS metric, 50000.0 AS allocated_value, 'monthly' AS period, 'CC-001' AS cost_center,
           CURRENT_DATE() - 90 AS effective_date, NULL AS expiry_date,
           50000.0 * 3.5 AS consumed_dbu_30d, 'RED' AS status UNION ALL
    SELECT 'ALLOC-0002', 'user', 'bob.garcia@metaanalytix.com', 'DBU', 50000, 'monthly', 'CC-001',
           CURRENT_DATE() - 90, NULL, 50000.0 * 3.3, 'RED' UNION ALL
    SELECT 'ALLOC-0003', 'group', 'Data Science', 'DBU', 150000, 'monthly', 'CC-001',
           CURRENT_DATE() - 90, NULL, 150000.0 * 3.5, 'RED' UNION ALL
    SELECT 'ALLOC-0004', 'group', 'Engineering', 'DBU', 120000, 'monthly', 'CC-002',
           CURRENT_DATE() - 90, NULL, 120000.0 * 0.75, 'GREEN' UNION ALL
    SELECT 'ALLOC-0005', 'group', 'Analytics', 'DBU', 100000, 'monthly', 'CC-003',
           CURRENT_DATE() - 90, NULL, 100000.0 * 0.85, 'YELLOW' UNION ALL
    SELECT 'ALLOC-0006', 'tag', 'Project X', 'DBU', 250000, 'monthly', 'CC-002',
           CURRENT_DATE() - 90, NULL, 250000.0 * 3.5, 'RED' UNION ALL
    SELECT 'ALLOC-0007', 'tag', 'Platform', 'DBU', 200000, 'monthly', 'CC-003',
           CURRENT_DATE() - 90, NULL, 200000.0 * 0.7, 'GREEN'
);

ALTER TABLE gold_allocations SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');

-- ============================================
-- 6. gold_tag_monitoring - Tag spend tracking
-- ============================================
CREATE OR REPLACE TABLE gold_tag_monitoring AS
SELECT 
    tag_key,
    tag_value,
    ROUND(total_cost, 2) AS total_cost_30d,
    ROUND(total_cost / 20, 2) AS total_dbu_30d,
    ROUND(total_cost * 100.0 / 4200000, 1) AS pct_of_total_cost,
    CASE WHEN tag_value = 'Project X' THEN 
         CONCAT('{"sql_warehouse": 0.5, "model_serving": 0.3, "jobs": 0.15, "other": 0.05}')
    ELSE 
         CONCAT('{"sql_warehouse": 0.6, "model_serving": 0.05, "jobs": 0.25, "other": 0.1}')
    END AS cost_breakdown_json,
    CASE WHEN tag_value = 'Project X' THEN 'model_serving' ELSE 'sql_warehouse' END AS top_feature,
    CASE WHEN tag_value = 'Project X' THEN 'Data Science' ELSE 'Engineering' END AS top_group,
    CASE WHEN tag_value = 'Project X' THEN 85.0 ELSE 15.0 + RAND() * 10 END AS trend_7d,
    CASE WHEN tag_value = 'Project X' THEN 200.0 ELSE 20.0 + RAND() * 15 END AS trend_30d,
    TRUE AS is_governed
FROM (
    SELECT 'project' AS tag_key, 'Project X' AS tag_value, 2856000 AS total_cost UNION ALL
    SELECT 'project', 'Platform', 420000 UNION ALL
    SELECT 'project', 'Core', 180000 UNION ALL
    SELECT 'project', 'Analytics', 150000 UNION ALL
    SELECT 'project', 'Data Science', 120000 UNION ALL
    SELECT 'project', 'Infrastructure', 100000 UNION ALL
    SELECT 'cost_center', 'CC-001', 1800000 UNION ALL
    SELECT 'cost_center', 'CC-002', 1200000 UNION ALL
    SELECT 'cost_center', 'CC-003', 800000 UNION ALL
    SELECT 'cost_center', 'CC-004', 250000 UNION ALL
    SELECT 'cost_center', 'CC-005', 150000
);

ALTER TABLE gold_tag_monitoring SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');

-- ============================================
-- 7. gold_time_series_aggregates
-- ============================================
CREATE OR REPLACE TABLE gold_time_series_aggregates AS
SELECT 
    'week' AS time_granularity,
    DATE_ADD(CURRENT_DATE()-84, (idx / 7) * 7) AS time_bucket,
    feature_type,
    compute_type,
    ROUND(base_cost * cost_mult * (0.9 + RAND() * 0.2), 2) AS total_cost,
    ROUND(base_cost * cost_mult / 20 * (0.9 + RAND() * 0.2), 2) AS total_dbu,
    CAST(base_cost * cost_mult / 50 * (0.8 + RAND() * 0.4) AS INT) AS query_count,
    ROUND(base_cost * cost_mult, 2) AS avg_daily_cost,
    ROUND(base_cost * cost_mult * 0.6, 2) AS min_cost,
    ROUND(base_cost * cost_mult * 1.8, 2) AS max_cost
FROM (
    SELECT idx,
        CASE 
            WHEN DATE_ADD(CURRENT_DATE()-84, idx) >= DATE_SUB(CURRENT_DATE(), 35) 
                 AND DATE_ADD(CURRENT_DATE()-84, idx) <= DATE_SUB(CURRENT_DATE(), 14) THEN 
                1.0 + 2.5 * (1.0 - ABS(DATEDIFF(DATE_ADD(CURRENT_DATE()-84, idx), DATE_SUB(CURRENT_DATE(), 21))) / 14.0)
            ELSE 1.0 + RAND() * 0.2
        END AS cost_mult,
        CASE 
            WHEN idx % 6 = 0 THEN 'sql_warehouse'
            WHEN idx % 6 = 1 THEN 'model_serving'
            WHEN idx % 6 = 2 THEN 'jobs_cluster'
            WHEN idx % 6 = 3 THEN 'serverless_compute'
            WHEN idx % 6 = 4 THEN 'genie_agent'
            ELSE 'ai_bi_dashboard'
        END AS feature_type
    FROM (SELECT EXPLODE(sequence(0, 11)) AS idx)
)
WHERE feature_type IN ('sql_warehouse', 'model_serving', 'jobs_cluster');

ALTER TABLE gold_time_series_aggregates SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0');

-- ============================================
-- Validation queries
-- ============================================
-- Check row counts
-- SELECT 'gold_cost_daily' AS tbl, COUNT(*) AS cnt FROM gold_cost_daily UNION ALL
-- SELECT 'gold_user_attribution', COUNT(*) FROM gold_user_attribution UNION ALL
-- SELECT 'gold_group_rollup', COUNT(*) FROM gold_group_rollup UNION ALL
-- SELECT 'gold_feature_attribution', COUNT(*) FROM gold_feature_attribution UNION ALL
-- SELECT 'gold_allocations', COUNT(*) FROM gold_allocations UNION ALL
-- SELECT 'gold_tag_monitoring', COUNT(*) FROM gold_tag_monitoring UNION ALL
-- SELECT 'gold_time_series_aggregates', COUNT(*) FROM gold_time_series_aggregates;
