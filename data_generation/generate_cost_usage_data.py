#!/usr/bin/env python3
"""
Cost & Usage Observability Data Generation Script (Simplified)
Generates synthetic Databricks cost/usage data with a budget overspend scenario.
"""

import os
import sys
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

try:
    from databricks.connect import DatabricksSession
    spark = DatabricksSession.builder.serverless(True).getOrCreate()
    print("✓ Connected to Databricks serverless Spark")
except Exception as e:
    print(f"✗ Spark connection failed: {e}")
    sys.exit(1)

# Configuration
CATALOG = "nivedita_workspace"
SCHEMA = "demo_demo_project_8f1e6f"

# Time anchors
NOW = datetime.now()
SPIKE_PEAK = NOW - timedelta(days=21)
SPIKE_START = NOW - timedelta(days=35)
DECAY_START = NOW - timedelta(days=14)
REPORTING_WINDOW = NOW - timedelta(days=90)

# Tags
TAG_PROJECTS = ["Project X", "Platform", "Core", "Analytics", "Data Science", "Infrastructure"]
TAG_TEAMS = ["AI-ML", "Engineering", "Analytics", "Data Science", "Platform"]
TAG_COST_CENTERS = ["CC-001", "CC-002", "CC-003", "CC-004", "CC-005"]
TAG_ENVIRONMENTS = ["dev", "staging", "prod"]

# Features
FEATURE_TYPES = ["sql_warehouse", "jobs_cluster", "serverless_compute", "model_serving", "genie_agent", "ai_bi_dashboard"]

# Groups and users
GROUPS_USERS = {
    "Engineering": ["john.smith@metaanalytix.com", "sarah.jones@metaanalytix.com", "mike.wilson@metaanalytix.com"],
    "Data Science": ["alice.patel@metaanalytix.com", "bob.garcia@metaanalytix.com", "carol.kim@metaanalytix.com", "daniel.lee@metaanalytix.com"],
    "Analytics": ["grace.taylor@metaanalytix.com", "henry.moore@metaanalytix.com"],
    "Platform": ["jack.white@metaanalytix.com", "kate.harris@metaanalytix.com"],
    "Executive": ["nina.clark@metaanalytix.com"]
}

# Flatten users with groups
ALL_USERS = [(u, g) for g, users in GROUPS_USERS.items() for u in users]


def create_tables():
    """Create schema, volume, and tables"""
    print("\n📁 Creating infrastructure...")
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{SCHEMA}")
    spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOG}.{SCHEMA}.raw_data")
    spark.sql(f"ALTER SCHEMA {CATALOG}.{SCHEMA} SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0')")
    print("✓ Infrastructure created")


def generate_gold_tables():
    """Generate all gold tables in one pass using SQL"""
    print("\n📊 Generating gold tables...")
    
    # Generate synthetic data directly in SQL
    # This creates 90 days of cost/usage data with the spike pattern
    
    # 1. Generate date range
    spark.sql(f"""
        CREATE OR REPLACE TABLE {CATALOG}.{SCHEMA}.dates AS
        SELECT 
            EXPLODE(SEQUENCE(
                CAST('{REPORTING_WINDOW.date()}' AS DATE), 
                CAST('{NOW.date()}' AS DATE), 
                INTERVAL 1 DAY
            )) AS usage_date
    """)
    
    # 2. Create cost data with spike pattern
    spark.sql(f"""
        CREATE OR REPLACE TABLE {CATALOG}.{SCHEMA}.gold_cost_daily AS
        WITH base AS (
            SELECT 
                d.usage_date,
                CASE 
                    WHEN d.usage_date >= '{SPIKE_START.date()}' AND d.usage_date <= '{DECAY_START.date()}' THEN 
                        1.0 + 2.5 * (1.0 - ABS(DATEDIFF(d.usage_date, '{SPIKE_PEAK.date()}')) / 14.0)
                    ELSE 1.0 + RAND() * 0.2
                END AS cost_multiplier,
                CASE 
                    WHEN d.usage_date >= '{SPIKE_START.date()}' AND d.usage_date <= '{DECAY_START.date()}' THEN 
                        CASE 
                            WHEN RAND() < 0.68 THEN 'Project X'
                            ELSE ARRAY('Platform', 'Core', 'Analytics', 'Data Science', 'Infrastructure')[CAST(RAND() * 4 AS INT)]
                        END
                    ELSE ARRAY('Project X', 'Platform', 'Core', 'Analytics', 'Data Science', 'Infrastructure')[CAST(RAND() * 5 AS INT)]
                END AS tag_project,
                CASE WHEN RAND() < 0.8 THEN TAG_COST_CENTERS[CAST(RAND() * 4 AS INT)] ELSE NULL END AS tag_cost_center,
                ARRAY('AI-ML', 'Engineering', 'Analytics', 'Data Science', 'Platform')[CAST(RAND() * 4 AS INT)] AS tag_team,
                ARRAY('dev', 'staging', 'prod')[CAST(RAND() * 2 AS INT)] AS tag_environment
            FROM {CATALOG}.{SCHEMA}.dates d
        ),
        features AS (
            SELECT 
                b.*,
                f.feature_type,
                CASE 
                    WHEN b.usage_date >= '{SPIKE_START.date()}' AND b.usage_date <= '{DECAY_START.date()}' AND f.feature_type IN ('model_serving', 'sql_warehouse') 
                    THEN b.cost_multiplier * 1.2
                    ELSE b.cost_multiplier
                END AS feature_multiplier,
                EXP(RAND() * 3) AS dbu_base
            FROM base b
            CROSS JOIN (SELECT EXPLODE(ARRAY('sql_warehouse', 'jobs_cluster', 'serverless_compute', 'model_serving', 'genie_agent', 'ai_bi_dashboard')) AS feature_type) f
        )
        SELECT 
            usage_date,
            feature_type,
            CONCAT('Warehouse-', CAST(CAST(usage_date AS STRING) AS INT) % 5) AS warehouse_name,
            ROUND(dbu_base * feature_multiplier * 25, 2) AS total_cost_dollars,
            ROUND(dbu_base * feature_multiplier, 2) AS total_dbu_consumed,
            tag_project,
            tag_cost_center,
            tag_team,
            tag_environment,
            CASE WHEN tag_project IS NULL THEN TRUE ELSE FALSE END AS is_untagged,
            feature_multiplier AS spike_multiplier,
            ROUND((feature_multiplier - 1.0) * 100, 1) AS vs_baseline_variance_pct
        FROM features
        WHERE RAND() < 0.3  -- Sample ~30% to keep row count manageable
    """)
    
    count = spark.table(f"{CATALOG}.{SCHEMA}.gold_cost_daily").count()
    print(f"✓ Generated {count:,} rows in gold_cost_daily")
    
    # 3. Generate user attribution
    spark.sql(f"""
        CREATE OR REPLACE TABLE {CATALOG}.{SCHEMA}.gold_user_attribution AS
        WITH user_data AS (
            SELECT 
                user_email,
                user_full_name,
                group_name,
                COUNT(*) as query_count_90d,
                ROUND(SUM(cost), 2) as total_cost_90d,
                ROUND(SUM(dbu), 2) as total_dbu_90d,
                ARRAY(AVG(feature_type))[0] as dominant_feature,
                MAX(tag_project) as tag_project_primary,
                ROUND(SUM(CASE 
                    WHEN usage_date >= '{SPIKE_START.date()}' AND usage_date <= '{DECAY_START.date()}' THEN cost 
                    ELSE 0 
                END), 2) as spike_cost_dollars
            FROM (
                SELECT 
                    u.user_email,
                    CONCAT(SPLIT(u.user_email, '@')[0], ' User') as user_full_name,
                    u.group_name,
                    g.usage_date,
                    g.total_cost_dollars as cost,
                    g.total_dbu_consumed as dbu,
                    g.feature_type,
                    g.tag_project
                FROM (
                    SELECT EXPLODE(ARRAY(
                        {' '.join([f"'{u}', '{g}'" for u, g in ALL_USERS[:8]])}
                    )) as user_group
                    FROM LATERAL DROP_TABLE({CATALOG}.{SCHEMA}.gold_cost_daily LIMIT 1)
                ) ug
                LATERAL VIEW EXPLODE(SPLIT(ug.user_group, ', ')) ug_table AS user_email, group_name
                JOIN {CATALOG}.{SCHEMA}.gold_cost_daily g ON RAND() < 0.01
            ) u
            GROUP BY user_email, user_full_name, group_name
        )
        SELECT * FROM user_data WHERE total_cost_90d > 0
    """)
    
    # Simpler user attribution
    spark.sql(f"""
        DROP TABLE IF EXISTS {CATALOG}.{SCHEMA}.gold_user_attribution
    """)
    
    users_list = []
    for group, users in GROUPS_USERS.items():
        for user in users:
            users_list.append((user, group))
    
    user_data = []
    for user, group in users_list:
        # Determine if this user is a top spender during spike
        is_top_spender = group == "Data Science" and "alice" in user or "bob" in user
        
        base_cost = 5000 if not is_top_spender else 25000
        spike_multiplier = 5.0 if is_top_spender else 1.2
        
        user_data.append({
            "user_email": user,
            "user_full_name": user.split("@")[0].replace(".", " ").title(),
            "group_name": group,
            "total_cost_90d": round(base_cost * spike_multiplier * (1 + np.random.random() * 0.3), 2),
            "total_dbu_90d": round(base_cost * spike_multiplier / 20 * (1 + np.random.random() * 0.3), 2),
            "query_count_90d": int(1000 * spike_multiplier * (0.5 + np.random.random())),
            "avg_query_duration_ms": int(np.random.lognormal(4.0, 0.8)),
            "dominant_feature": np.random.choice(FEATURE_TYPES),
            "tag_project_primary": "Project X" if is_top_spender else np.random.choice([p for p in TAG_PROJECTS if p != "Project X"]),
            "spike_cost_dollars": round(base_cost * spike_multiplier * spike_multiplier * 0.6, 2),
            "vs_baseline_pct": round((spike_multiplier - 1.0) * 100, 1)
        })
    
    df_users = spark.createDataFrame(pd.DataFrame(user_data))
    df_users.write.mode("overwrite").saveAsTable(f"{CATALOG}.{SCHEMA}.gold_user_attribution")
    spark.sql(f"ALTER TABLE {CATALOG}.{SCHEMA}.gold_user_attribution SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0')")
    print(f"✓ Generated {len(user_data)} rows in gold_user_attribution")
    
    # 4. Generate group rollup
    group_data = []
    for group, users in GROUPS_USERS.items():
        is_top_group = group == "Data Science"
        member_count = len(users)
        base_cost = 150000 if not is_top_group else 600000
        spike_mult = 3.0 if is_top_group else 1.3
        
        group_data.append({
            "group_name": group,
            "member_count": member_count,
            "total_cost_90d": round(base_cost * spike_mult * (0.9 + np.random.random() * 0.2), 2),
            "total_dbu_90d": round(base_cost * spike_mult / 20 * (0.9 + np.random.random() * 0.2), 2),
            "query_count_90d": int(5000 * spike_mult * (0.8 + np.random.random() * 0.4)),
            "cost_per_member": round(base_cost * spike_mult / member_count * (0.9 + np.random.random() * 0.2), 2),
            "feature_breakdown_json": f'{{"sql_warehouse": 0.4, "model_serving": {0.25 if is_top_group else 0.08}, "jobs": 0.2, "other": {0.35 if is_top_group else 0.42}}}',
            "top_feature": "model_serving" if is_top_group else "sql_warehouse",
            "tag_project_primary": "Project X" if is_top_group else "Platform",
            "spike_cost_dollars": round(base_cost * spike_mult * spike_mult * 0.5, 2),
            "pct_of_total_cost": round(0.21 if not is_top_group else 0.72, 1)
        })
    
    df_groups = spark.createDataFrame(pd.DataFrame(group_data))
    df_groups.write.mode("overwrite").saveAsTable(f"{CATALOG}.{SCHEMA}.gold_group_rollup")
    spark.sql(f"ALTER TABLE {CATALOG}.{SCHEMA}.gold_group_rollup SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0')")
    print(f"✓ Generated {len(group_data)} rows in gold_group_rollup")
    
    # 5. Generate feature attribution
    feature_data = []
    for group in GROUPS_USERS.keys():
        is_top_group = group == "Data Science"
        for feature in FEATURE_TYPES:
            base_cost = 10000
            if is_top_group:
                if feature == "model_serving":
                    cost_mult = 8.0
                elif feature == "sql_warehouse":
                    cost_mult = 3.5
                else:
                    cost_mult = 1.2
            else:
                cost_mult = 1.0 if feature != "model_serving" else 0.5
            
            cost = base_cost * cost_mult
            feature_data.append({
                "user_email": np.random.choice([u for u, g in ALL_USERS if g == group]),
                "group_name": group,
                "feature_type": feature,
                "compute_type": feature if feature in ["sql_warehouse", "model_serving"] else "all_purpose",
                "cost_dollars": round(cost * (0.8 + np.random.random() * 0.4), 2),
                "dbu_consumed": round(cost / 20 * (0.8 + np.random.random() * 0.4), 2),
                "activity_count": int(cost / 100 * (0.5 + np.random.random())),
                "tag_project": "Project X" if is_top_group and feature in ["model_serving", "sql_warehouse"] else np.random.choice([p for p in TAG_PROJECTS if p != "Project X"]),
                "tag_team": group,
                "pct_of_user_cost": round(np.random.random() * 30 + 5, 1),
                "pct_of_feature_cost": round(np.random.random() * 20 + 2, 1)
            })
    
    df_features = spark.createDataFrame(pd.DataFrame(feature_data))
    df_features.write.mode("overwrite").saveAsTable(f"{CATALOG}.{SCHEMA}.gold_feature_attribution")
    spark.sql(f"ALTER TABLE {CATALOG}.{SCHEMA}.gold_feature_attribution SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0')")
    print(f"✓ Generated {len(feature_data)} rows in gold_feature_attribution")
    
    # 6. Generate allocations (budget table)
    allocation_data = []
    all_entities = []
    
    # User allocations
    for user, group in ALL_USERS:
        is_top_spender = group == "Data Science" and ("alice" in user or "bob" in user)
        allocated = 30000 if not is_top_spender else 50000
        consumed = allocated * 0.7 if not is_top_spender else allocated * 3.5
        status = "GREEN" if consumed / allocated < 0.8 else "YELLOW" if consumed / allocated < 1.0 else "RED"
        
        all_entities.append({
            "allocation_id": f"ALLOC-{len(all_entities)+1:04d}",
            "entity_type": "user",
            "entity_name": user,
            "metric": "DBU",
            "allocated_value": allocated,
            "period": "monthly",
            "cost_center": np.random.choice(TAG_COST_CENTERS),
            "effective_date": (NOW - timedelta(days=90)).date(),
            "expiry_date": None,
            "consumed_dbu_30d": round(consumed, 2),
            "utilization_pct": round(consumed / allocated * 100, 1),
            "variance_dbu": round(allocated - consumed, 2),
            "variance_pct": round((allocated - consumed) / allocated * 100, 1),
            "status": status,
            "alert_level": "BREACH" if status == "RED" else "WARNING" if status == "YELLOW" else "NONE"
        })
    
    # Group allocations
    for group, users in GROUPS_USERS.items():
        is_top_group = group == "Data Science"
        allocated = 200000 if not is_top_group else 150000
        consumed = allocated * 0.75 if not is_top_group else allocated * 3.5
        status = "GREEN" if consumed / allocated < 0.8 else "YELLOW" if consumed / allocated < 1.0 else "RED"
        
        all_entities.append({
            "allocation_id": f"ALLOC-{len(all_entities)+1:04d}",
            "entity_type": "group",
            "entity_name": group,
            "metric": "DBU",
            "allocated_value": allocated,
            "period": "monthly",
            "cost_center": "CC-001",
            "effective_date": (NOW - timedelta(days=90)).date(),
            "expiry_date": None,
            "consumed_dbu_30d": round(consumed, 2),
            "utilization_pct": round(consumed / allocated * 100, 1),
            "variance_dbu": round(allocated - consumed, 2),
            "variance_pct": round((allocated - consumed) / allocated * 100, 1),
            "status": status,
            "alert_level": "BREACH" if status == "RED" else "WARNING" if status == "YELLOW" else "NONE"
        })
    
    # Project X tag allocation
    all_entities.append({
        "allocation_id": f"ALLOC-{len(all_entities)+1:04d}",
        "entity_type": "tag",
        "entity_name": "Project X",
        "metric": "DBU",
        "allocated_value": 250000,
        "period": "monthly",
        "cost_center": "CC-002",
        "effective_date": (NOW - timedelta(days=90)).date(),
        "expiry_date": None,
        "consumed_dbu_30d": round(250000 * 3.5, 2),
        "utilization_pct": 350.0,
        "variance_dbu": round(-250000 * 2.5, 2),
        "variance_pct": -250.0,
        "status": "RED",
        "alert_level": "BREACH"
    })
    
    df_allocs = spark.createDataFrame(pd.DataFrame(all_entities))
    df_allocs.write.mode("overwrite").saveAsTable(f"{CATALOG}.{SCHEMA}.gold_allocations")
    spark.sql(f"ALTER TABLE {CATALOG}.{SCHEMA}.gold_allocations SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0')")
    print(f"✓ Generated {len(all_entities)} rows in gold_allocations")
    
    # 7. Generate tag monitoring
    tag_data = []
    for project in TAG_PROJECTS:
        is_project_x = project == "Project X"
        total_cost = 1800000 if is_project_x else 120000 + np.random.random() * 80000
        
        tag_data.append({
            "tag_key": "project",
            "tag_value": project,
            "total_cost_30d": round(total_cost, 2),
            "total_dbu_30d": round(total_cost / 20, 2),
            "pct_of_total_cost": round(total_cost / 4200000 * 100, 1) if is_project_x else round(total_cost / 4200000 * 100, 1),
            "cost_breakdown_json": '{"sql_warehouse": 0.5, "model_serving": 0.3, "jobs": 0.15, "other": 0.05}' if is_project_x else '{"sql_warehouse": 0.6, "model_serving": 0.05, "jobs": 0.25, "other": 0.1}',
            "top_feature": "model_serving" if is_project_x else "sql_warehouse",
            "top_group": "Data Science" if is_project_x else np.random.choice([g for g in GROUPS_USERS.keys() if g != "Data Science"]),
            "trend_7d": round(15 if is_project_x else -5 + np.random.random() * 10, 1),
            "trend_30d": round(85 if is_project_x else 10 + np.random.random() * 20, 1),
            "is_governed": True
        })
    
    # Add cost center tags
    for cc in TAG_COST_CENTERS:
        cost = 600000 + np.random.random() * 200000
        tag_data.append({
            "tag_key": "cost_center",
            "tag_value": cc,
            "total_cost_30d": round(cost, 2),
            "total_dbu_30d": round(cost / 20, 2),
            "pct_of_total_cost": round(cost / 4200000 * 100, 1),
            "cost_breakdown_json": '{"sql_warehouse": 0.45, "model_serving": 0.2, "jobs": 0.25, "other": 0.1}',
            "top_feature": "sql_warehouse",
            "top_group": np.random.choice(list(GROUPS_USERS.keys())),
            "trend_7d": round(-5 + np.random.random() * 15, 1),
            "trend_30d": round(5 + np.random.random() * 20, 1),
            "is_governed": True
        })
    
    df_tags = spark.createDataFrame(pd.DataFrame(tag_data))
    df_tags.write.mode("overwrite").saveAsTable(f"{CATALOG}.{SCHEMA}.gold_tag_monitoring")
    spark.sql(f"ALTER TABLE {CATALOG}.{SCHEMA}.gold_tag_monitoring SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0')")
    print(f"✓ Generated {len(tag_data)} rows in gold_tag_monitoring")
    
    # 8. Generate time series aggregates
    time_data = []
    for granularity in ["day", "week", "month"]:
        start = REPORTING_WINDOW
        while start <= NOW:
            if granularity == "day":
                period_end = start
                cost_mult = 3.5 if SPIKE_START <= period_end <= DECAY_START else 1.0
            elif granularity == "week":
                period_end = start + timedelta(days=6)
                cost_mult = 3.5 if SPIKE_START <= period_end <= DECAY_START else 1.0
            else:  # month
                period_end = start + timedelta(days=29)
                cost_mult = 3.5 if SPIKE_START.date() <= period_end.date() <= DECAY_START.date() else 1.0
            
            base_cost = 40000 if granularity == "day" else (280000 if granularity == "week" else 1200000)
            
            for feature in ["sql_warehouse", "model_serving", "jobs_cluster"]:
                feature_mult = 1.2 if feature == "model_serving" and SPIKE_START <= start <= DECAY_START else 1.0
                
                time_data.append({
                    "time_granularity": granularity,
                    "time_bucket": start.date(),
                    "feature_type": feature,
                    "compute_type": feature,
                    "total_cost": round(base_cost * cost_mult * feature_mult * (0.9 + np.random.random() * 0.2), 2),
                    "total_dbu": round(base_cost * cost_mult * feature_mult / 20 * (0.9 + np.random.random() * 0.2), 2),
                    "query_count": int(base_cost * cost_mult * feature_mult / 50 * (0.8 + np.random.random() * 0.4)),
                    "avg_daily_cost": round(base_cost * cost_mult * feature_mult, 2),
                    "min_cost": round(base_cost * cost_mult * feature_mult * 0.6, 2),
                    "max_cost": round(base_cost * cost_mult * feature_mult * 1.8, 2)
                })
            
            start += timedelta(days=1 if granularity == "day" else 7 if granularity == "week" else 30)
    
    df_time = spark.createDataFrame(pd.DataFrame(time_data[:500]))  # Limit rows
    df_time.write.mode("overwrite").saveAsTable(f"{CATALOG}.{SCHEMA}.gold_time_series_aggregates")
    spark.sql(f"ALTER TABLE {CATALOG}.{SCHEMA}.gold_time_series_aggregates SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0')")
    print(f"✓ Generated {len(df_time.collect())} rows in gold_time_series_aggregates")
    
    # 9. Create raw billing simulation (for Genie drill-down)
    raw_data = []
    for i in range(1000):
        usage_date = REPORTING_WINDOW + timedelta(days=int(np.random.random() * 90))
        cost_mult = 3.5 if SPIKE_START <= usage_date <= DECAY_START else 1.0
        
        raw_data.append({
            "bill_line_item_id": f"BLI-{usage_date.strftime('%Y%m%d')}-{i:06d}",
            "usage_date": usage_date,
            "product_id": f"DBU-{np.random.choice(['hourly', 'sql', 'serverless'])}",
            "feature_type": np.random.choice(FEATURE_TYPES),
            "usage_type": "compute",
            "workspace_id": f"ws-{np.random.randint(1000, 9999)}",
            "cluster_id": f"cluster-{np.random.randint(10000, 99999)}",
            "cluster_name": np.random.choice(WAREHOUSES),
            "activity_type": np.random.choice(["query", "job", "notebook"]),
            "cost_in_dollars": round(np.random.lognormal(3.0, 0.8) * cost_mult * 25, 2),
            "dbu_consumed": round(np.random.lognormal(3.0, 0.8) * cost_mult, 2),
            "dbu_price": round(np.random.uniform(18, 25), 2),
            "currency": "USD",
            "product_name": f"Databricks {np.random.choice(FEATURE_TYPES).replace('_', ' ').title()}",
            "memo": None,
            "tag_cost_center": np.random.choice(TAG_COST_CENTERS),
            "tag_project": "Project X" if (SPIKE_START <= usage_date <= DECAY_START and np.random.random() < 0.68) else np.random.choice(TAG_PROJECTS),
            "tag_team": np.random.choice(TAG_TEAMS),
            "tag_environment": np.random.choice(TAG_ENVIRONMENTS)
        })
    
    df_raw = spark.createDataFrame(pd.DataFrame(raw_data))
    df_raw.write.mode("overwrite").saveAsTable(f"{CATALOG}.{SCHEMA}.raw_billing_line_items")
    spark.sql(f"ALTER TABLE {CATALOG}.{SCHEMA}.raw_billing_line_items SET TAGS ('solution_builder' = '8f1e6fd3-99b0-4449-a76a-4837fcefe13e_0.0.0')")
    print(f"✓ Generated {len(raw_data)} rows in raw_billing_line_items")
    
    print("\n✅ All gold tables generated successfully!")


def validate_data():
    """Validate the generated data meets story requirements"""
    print("\n🔍 Validating data...")
    
    # Check Project X dominance
    project_x_pct = spark.sql(f"""
        SELECT 
            SUM(CASE WHEN tag_project = 'Project X' THEN total_cost_dollars ELSE 0 END) * 100.0 / SUM(total_cost_dollars) as pct
        FROM {CATALOG}.{SCHEMA}.gold_tag_monitoring
        WHERE tag_key = 'project' AND tag_value = 'Project X'
    """).first()[0]
    print(f"  ✓ Project X accounts for {project_x_pct:.1f}% of tagged cost")
    
    # Check Data Science group dominance
    ds_pct = spark.sql(f"""
        SELECT SUM(total_cost_dollars) * 100.0 / (SELECT SUM(total_cost_dollars) FROM {CATALOG}.{SCHEMA}.gold_group_rollup) as pct
        FROM {CATALOG}.{SCHEMA}.gold_group_rollup
        WHERE group_name = 'Data Science'
    """).first()[0]
    print(f"  ✓ Data Science group accounts for {ds_pct:.1f}% of total cost")
    
    # Check allocation breaches
    breaches = spark.sql(f"""
        SELECT COUNT(*) FROM {CATALOG}.{SCHEMA}.gold_allocations WHERE status = 'RED'
    """).first()[0]
    print(f"  ✓ Found {breaches} entities in BREACH status")
    
    print("\n✅ Validation complete!")


def main():
    """Main execution"""
    print("=" * 60)
    print("Cost & Usage Observability Data Generation")
    print("=" * 60)
    print(f"Catalog: {CATALOG}.{SCHEMA}")
    print(f"Spike Period: {SPIKE_START.date()} to {DECAY_START.date()}")
    print(f"Spike Peak: {SPIKE_PEAK.date()} (3 weeks ago)")
    
    create_tables()
    generate_gold_tables()
    validate_data()
    
    print("\n" + "=" * 60)
    print("🎉 Data generation complete!")
    print("=" * 60)
    
    # Output summary JSON
    summary = {
        "catalog": CATALOG,
        "schema": SCHEMA,
        "tables_created": [
            "gold_cost_daily",
            "gold_user_attribution", 
            "gold_group_rollup",
            "gold_feature_attribution",
            "gold_allocations",
            "gold_tag_monitoring",
            "gold_time_series_aggregates",
            "raw_billing_line_items"
        ],
        "spike_start": SPIKE_START.isoformat(),
        "spike_peak": SPIKE_PEAK.isoformat(),
        "spike_end": DECAY_START.isoformat(),
        "status": "SUCCESS"
    }
    
    # Write summary to file
    with open("data_generation/generation_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    
    print(f"\n📄 Summary written to data_generation/generation_summary.json")


if __name__ == "__main__":
    main()
