# Databricks notebook source
"""
Deploy the Cost & Usage Observability Genie Agent.

Parameters:
- catalog: Unity Catalog name
- schema: Schema name  
- warehouse_id: SQL Warehouse ID

Outputs (task values):
- genie_space_id: The created/updated Genie space ID
"""

# COMMAND ----------

dbutils.widgets.text("catalog", "", "Catalog")
dbutils.widgets.text("schema",  "", "Schema")
dbutils.widgets.text("warehouse_id", "", "Warehouse ID")

catalog = dbutils.widgets.get("catalog")
schema = dbutils.widgets.get("schema")
warehouse_id = dbutils.widgets.get("warehouse_id")

assert catalog and schema and warehouse_id, "catalog + schema + warehouse_id are required"

# COMMAND ----------

import json
import os
import time
from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound

# Genie space configuration
SPACE_TITLE = "Cost Observability Copilot"
description = """Cost & Usage Observability for MetaAnalytix. Elena Ruiz (VP Finance) investigates DBU overspend: 
$4.2M total (3.5x budget of $1.2M), with "Project X" tag responsible for 68% of excess. 
AI/BI warehouse ($1.8M) and Model Serving ($720K) are the drivers. Use suggested questions 
to explore cost by user/group/feature/tag, compare against allocations, and identify breaches."""

# Tables in scope
tables = [
    {"identifier": f"{catalog}.{schema}.gold_cost_daily", "description": "Daily cost by feature/warehouse"},
    {"identifier": f"{catalog}.{schema}.gold_usage_trends", "description": "DBU trends by compute type"},
    {"identifier": f"{catalog}.{schema}.gold_user_attribution", "description": "Per-user cost breakdown"},
    {"identifier": f"{catalog}.{schema}.gold_feature_attribution", "description": "User × Feature matrix"},
    {"identifier": f"{catalog}.{schema}.gold_group_rollup", "description": "Group-level aggregations"},
    {"identifier": f"{catalog}.{schema}.gold_allocations", "description": "Budget allocations + variance"},
    {"identifier": f"{catalog}.{schema}.gold_tag_monitoring", "description": "Tag-wise spend + coverage"},
    {"identifier": f"{catalog}.{schema}.gold_time_series_aggregates", "description": "Pre-aggregated by time grain"}
]

# Sample questions (chips)
sample_questions = [
    "What's our total DBU cost this month and how does it compare to budget?",
    "Show me the cost spike from 3 weeks ago and what caused it.",
    "Which tag accounts for the most overspend? Break down by project.",
    "What Databricks features are driving the highest costs?",
    "Who are the top 5 spenders this month? Show their cost by feature.",
    "Which groups are over budget? Show utilization percentage and status.",
    "What's the total overspend vs allocated budget? Show variance by group.",
    "What percentage of our cost is properly tagged? Show untagged spend."
]

# Text instructions (context for the agent)
text_instructions = [
    {
        "text": """You are the Cost Observability Copilot, a financial analyst assistant for Elena Ruiz (VP Finance at MetaAnalytix). 
Your job is to help investigate DBU cost anomalies, trace them to users/groups/features/tags, and compare 
against budget allocations.

KEY NUMBERS:
- Monthly budget: $1.2M (100% = 1.0 utilization)
- Current total: $4.2M (350% of budget)
- Peak was 3 weeks ago at $4.2M spike
- "Project X" tag: 68% of excess ($2.8M of the $4M overrun)
- AI/BI warehouse cost on Project X: $1.8M
- Model Serving cost on Project X: $720K
- Top 5 users account for 60% of spike consumption
- Data Science group: 72% of spike cost

ANALYSIS APPROACH:
1. For "what's the total cost?" → aggregate from gold_cost_daily or gold_group_rollup
2. For "who spent the most?" → query gold_user_attribution, order by total_cost DESC
3. For "why is X over budget?" → join gold_allocations with gold_feature_attribution, show variance
4. For "which tag is driving cost?" → query gold_tag_monitoring, aggregate by tag_value
5. For "show me the timeline" → use gold_time_series_aggregates with appropriate granularity

BE PRECISE WITH NUMBERS:
- Always include units ($, DBU, %)
- Compare to baseline when discussing spikes
- Use 2 decimal places for percentages
- Round large dollar amounts to $X.XM format

TAGS TO TRACK:
- cost-center (CC-001, CC-002, etc.)
- project (Project X, Platform, Core, etc.)
- team (AI-ML, Engineering, Analytics)
- environment (dev, staging, prod)

ALERT THRESHOLDS:
- GREEN: <80% of allocation
- YELLOW: 80-100% of allocation  
- RED: >100% of allocation (BREACH)"""
    }
]

# Build the serialized space payload
serialized_space = {
    "config": {
        "sample_questions": sample_questions
    },
    "data_sources": {
        "tables": tables
    },
    "instructions": {
        "text_instructions": text_instructions
    }
}

print(f"Deploying Genie Agent: '{SPACE_TITLE}'")
print(f"  catalog.schema: {catalog}.{schema}")
print(f"  warehouse: {warehouse_id}")
print(f"  tables: {len(tables)}")
print(f"  sample_questions: {len(sample_questions)}")

# COMMAND ----------

w = WorkspaceClient()

# Search for existing space with this title
existing_id = None
page_token = None

while existing_id is None:
    resp = w.genie.list_spaces(page_size=200, page_token=page_token)
    for sp in (resp.spaces or []):
        if sp.title == SPACE_TITLE:
            # Check if tables are in scope
            got = w.api_client.do("GET", f"/api/2.0/genie/spaces/{sp.space_id}",
                                  query={"include_serialized_space": "true"})
            ser = json.loads(got.get("serialized_space", "{}"))
            space_tables = [t["identifier"] for t in ser.get("data_sources", {}).get("tables", [])]
            if all(t.startswith(f"{catalog}.{schema}.") for t in space_tables):
                existing_id = sp.space_id
                print(f"Found existing space: {existing_id}")
                break
    if not getattr(resp, "next_page_token", None):
        break
    page_token = resp.next_page_token

# COMMAND ----------

if existing_id:
    print(f"Updating space {existing_id}...")
    w.genie.update_space(
        space_id=existing_id,
        warehouse_id=warehouse_id,
        title=SPACE_TITLE,
        description=description,
        serialized_space=json.dumps(serialized_space)
    )
    space_id = existing_id
else:
    print("Creating new space...")
    created = w.genie.create_space(
        warehouse_id=warehouse_id,
        title=SPACE_TITLE,
        description=description,
        serialized_space=json.dumps(serialized_space)
    )
    space_id = created.space_id

print(f"Genie agent ready: {space_id}")

# COMMAND ----------

dbutils.jobs.taskValues.set(key="genie_space_id", value=space_id)
print(f"task value set: genie_space_id = {space_id}")
