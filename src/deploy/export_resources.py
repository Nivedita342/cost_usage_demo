# Databricks notebook source
"""
Export the resolved demo resource IDs as the job's exit value.
Final task - collects all resources and exits as JSON.

Parameters:
- catalog, schema, app_name
- dashboard_id, pipeline_id, warehouse_id
- genie_space_id (from task value)
"""

# COMMAND ----------

import json

# Widgets
dbutils.widgets.text("catalog", "", "Catalog")
dbutils.widgets.text("schema",  "", "Schema")
dbutils.widgets.text("app_name", "", "App Name")
dbutils.widgets.text("dashboard_id", "", "Dashboard ID")
dbutils.widgets.text("pipeline_id", "", "Pipeline ID")
dbutils.widgets.text("warehouse_id", "", "Warehouse ID")
dbutils.widgets.text("genie_space_id", "", "Genie Space ID")

# Gather values
vals = {
    "catalog": dbutils.widgets.get("catalog"),
    "schema": dbutils.widgets.get("schema"),
    "app_name": dbutils.widgets.get("app_name"),
    "dashboard_id": dbutils.widgets.get("dashboard_id"),
    "pipeline_id": dbutils.widgets.get("pipeline_id"),
    "warehouse_id": dbutils.widgets.get("warehouse_id"),
    "genie_space_id": dbutils.widgets.get("genie_space_id"),
}

# Validate task value substitution
if vals["genie_space_id"].startswith("{{") and vals["genie_space_id"].endswith("}}"):
    raise RuntimeError(f"genie_space_id={vals['genie_space_id']!r} - task value substitution didn't fire.")

# Build export
resources = {
    "catalog": vals["catalog"],
    "schema": vals["schema"],
    "warehouse_id": vals["warehouse_id"],
    "pipeline_id": vals["pipeline_id"],
    "dashboard_id": vals["dashboard_id"],
    "genie_space_id": vals["genie_space_id"],
    "data_generation_status": "completed"
}

print("Exporting resources:")
for k, v in resources.items():
    print(f"  {k} = {v}")

# COMMAND ----------

dbutils.notebook.exit(json.dumps(resources))
