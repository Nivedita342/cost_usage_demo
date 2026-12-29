# Databricks notebook source
"""
Data generation task for the Cost & Usage Observability demo.
Runs the SQL script to create all gold tables.

Parameters:
- catalog: Unity Catalog name
- schema: Schema name
"""

# COMMAND ----------

dbutils.widgets.text("catalog", "", "Catalog")
dbutils.widgets.text("schema",  "", "Schema")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")

assert catalog and schema, "catalog + schema are required"

# COMMAND ----------

# Read and execute the SQL script
import os

notebook_path = dbutils.notebook.entry_point.getDbutils().notebook().getContext().notebookPath().get()
bundle_root = os.path.dirname(os.path.dirname(os.path.dirname(notebook_path)))
sql_path = f"/Workspace{bundle_root}/data_generation/create_gold_tables.sql"

print(f"Loading SQL script: {sql_path}")

with open(sql_path) as f:
    sql_content = f.read()

# Substitute catalog/schema in the SQL
sql_content = sql_content.replace("nivedita_workspace", catalog)
sql_content = sql_content.replace("demo_demo_project_8f1e6f", schema)

print(f"Executing SQL to create gold tables in {catalog}.{schema}...")

# COMMAND ----------

# Execute each statement
statements = [s.strip() for s in sql_content.split(';') if s.strip() and not s.strip().startswith('--')]

for i, stmt in enumerate(statements):
    if stmt and not stmt.startswith('--'):
        try:
            spark.sql(stmt)
            print(f"✓ Executed statement {i+1}")
        except Exception as e:
            print(f"✗ Error on statement {i+1}: {e}")
            raise

# COMMAND ----------

# Validate tables were created
tables = [
    "gold_cost_daily",
    "gold_user_attribution",
    "gold_group_rollup",
    "gold_feature_attribution",
    "gold_allocations",
    "gold_tag_monitoring",
    "gold_time_series_aggregates"
]

print(f"\nValidating tables in {catalog}.{schema}:")
for table in tables:
    try:
        df = spark.sql(f"SELECT COUNT(*) as cnt FROM {catalog}.{schema}.{table}")
        count = df.first()[0]
        print(f"  ✓ {table}: {count} rows")
    except Exception as e:
        print(f"  ✗ {table}: {e}")
        raise

print("\n✅ Data generation complete!")

# COMMAND ----------

dbutils.notebook.exit({"status": "success", "catalog": catalog, "schema": schema})
