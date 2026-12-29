# User's original brief (verbatim — authoritative source of intent)

> This is exactly what the user provided, captured unaltered. Treat it
> as the source of truth for the demo's intent. Preserve its specifics
> (names, numbers, entities, requirements, phrasing) end-to-end; do not
> dilute them into a shorter summary.

Build a complete, end-to-end Databricks Cost & Usage Observability solution as a SINGLE packaged offering 
I can demo and resell to clients. Treat all requirements below as one product, not separate features.
 
## Goal
A unified Cost, Usage, and Consumption Observability platform on Databricks that gives visibility 
into WHO spent what, on WHICH Databricks feature, at WHAT time granularity, and how it compares 
to allocated budgets — for users, groups, and tags.
 
## Core capabilities (all mandatory, delivered together)
1. Cost Monitoring — DBU cost and dollar cost by day/feature/warehouse, from billing system tables.
2. Usage Observability — DBU consumption trends: by compute type (SQL warehouses, Jobs/clusters, 
   serverless, Model Serving), by feature, and over time.
3. User-wise Observability — per-user DBU usage, cost, query counts, query durations, and query 
   workload patterns (from system.query.history).
4. User & Feature-wise Cost Attribution — map cost to Databricks features per user/group:
   AI/BI Dashboards & queries, Genie Agents, Custom LLMs served through AI Gateway / Model Serving, 
   Jobs/pipelines, Notebooks, SQL warehouses. Where direct attribution isn't in a single system table, 
   join lineage/audit metadata in Unity Catalog to achieve it.
5. Group-wise Observability — roll up user consumption to Unity Catalog/Account groups; show top 
   spender groups and per-group feature breakdowns.
6. Allocated vs Consumed DBUs — track DBU consumption per user and per group against allocated/ 
   budgeted DBUs.
7. Allocated vs Used Comparison Matrix — a clear matrix (user/group/tag vs allocated vs used vs 
   variance % vs status) with drill-down.
8. Tag-wise Monitoring — observability grouped by custom and governed tags (cost-center, 
   project, team, environment), with a tag coverage report flagging untagged spend.
9. Time granularity — every insight must support Daily, Weekly, Monthly, Quarterly, and Yearly 
   views with a user-selectable timeline filter.
 
## Hard constraints
- Use ONLY resources within Unity Catalog: system tables (system.billing.*, system.query.history, 
  system.access.audit, system.compute.*, and other system.* metadata), Unity Catalog tags, governed 
  tags, UC groups, lineage, and any data you materialize into UC tables/schemas.
- No reliance on external tools, APIs outside the workspace, or raw workspace filesystem scraping.
- Budget allocation data: if no allocation source exists in UC, create a governed UC table 
  (e.g., a dbu_allocations table) as the source of truth for allocated DBUs per user/group/tag.
- Deliver as production-quality assets in a dedicated UC schema + project folder, organized 
  like a reusable solution accelerator (config-driven, parameterized by catalog/schema).
 
## Expected deliverables
- A medallion-style data pipeline (raw system table views/ingestion → curated consumption & cost 
  fact tables → feature-attribution marts) materialized in Unity Catalog.
- An interactive dashboard(s) covering all 9 capabilities, with the timeline selector 
  (daily/weekly/monthly/quarterly/yearly) and the allocated-vs-used matrix.
- Suggested data quality alerts (e.g., spikes in cost, budget threshold breaches, untagged usage).
- A README/documentation describing architecture, data sources, setup steps, and how a new 
  client onboards (allocations, tags, groups).
 
## Architecture guidance
- Recommend whether to use Lakehouse (Delta tables) vs Lakebase (Postgres) for the curated 
  consumption layer, with justification for the choice.
- Design for scale: system tables can be large; use incremental processing, partition/clustering 
  strategy, and efficient joins for user-feature cost attribution.
 
Start by exploring the available system.* tables to confirm exactly which fields support each 
capability (especially AI/BI, Genie, and Model Serving cost attribution), then present a short 
architecture plan before building.
