# Deploy — Cost & Usage Observability

## Prerequisites

- Databricks CLI **v0.283.0+** (for dashboard `dataset_catalog`/`dataset_schema` rewriting)
- Workspace: `dbc-a3dc51b6-3274.cloud.databricks.com`
- SQL Warehouse ID: `2900507eb0f16a78`

## Deploy Commands

```bash
# 1. Deploy resource shells (schema, pipeline, dashboard, setup job)
databricks bundle deploy --var catalog=nivedita_workspace --var schema=demo_demo_project_8f1e6f --var warehouse_id=2900507eb0f16a78

# 2. Run the setup job (generate data → run pipeline → deploy Genie → export IDs)
databricks bundle run cost_usage_setup --var catalog=nivedita_workspace --var schema=demo_demo_project_8f1e6f --var warehouse_id=2900507eb0f16a78
```

## What Gets Created

After step 2 completes, the following resources will exist:

| Resource | Name | Description |
|----------|------|-------------|
| Schema | `demo_demo_project_8f1e6f` | Unity Catalog schema for demo data |
| Tables | `gold_*` | 7 gold marts for cost/usage analysis |
| Pipeline | `Cost & Usage Pipeline` | SDP pipeline (currently runs SQL generation) |
| Dashboard | `Cost & Usage Observability Dashboard` | AI/BI dashboard (linked to deployed resources panel) |
| Genie Space | `Cost Observability Copilot` | Natural language query agent |

## Access the Demo

- **Dashboard**: Open the Databricks App and check the **Deployed Resources** panel for the dashboard link
- **Genie**: In Genie, look for "Cost Observability Copilot" space

## Teardown

```bash
databricks bundle destroy --auto-approve
```

> **Note**: This does NOT drop the UC tables/volumes. To fully clean up:
> ```sql
> DROP SCHEMA nivedita_workspace.demo_demo_project_8f1e6f CASCADE;
> ```

## Troubleshooting

### Genie deployment fails
- Ensure tables exist before running the Genie task (run `generate_data` first)
- Check that warehouse is active and accessible

### Dashboard shows "TABLE_OR_VIEW_NOT_FOUND"
- Run the setup job again to ensure tables are populated
- Verify SQL warehouse has access to the catalog/schema

### Task value substitution errors
- Ensure CLI is v0.283.0+
- Check that previous tasks completed successfully before dependent tasks
