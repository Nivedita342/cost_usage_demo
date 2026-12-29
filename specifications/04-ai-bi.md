SELECT 
    entity_name AS group_name,
    allocated_dbu,
    consumed_dbu_30d,
    ROUND(utilization_pct, 1) AS util_pct,
    ROUND(variance_dbu, 0) AS variance_dbu,
    ROUND(variance_pct, 1) AS variance_pct,
    status,
    CASE 
        WHEN status = 'RED' THEN 'BREACH - immediate action needed'
        WHEN status = 'YELLOW' THEN 'WARNING - approaching budget'
        ELSE 'OK - within budget'
    END AS alert_message
FROM gold_allocations
WHERE entity_type = 'group'
ORDER BY variance_dbu ASC
LIMIT 10
```

**4. Tag coverage report:**
```sql
SELECT 
    SUM(CASE WHEN tag_project IS NULL AND tag_cost_center IS NULL THEN total_cost_dollars ELSE 0 END) AS untagged_cost,
    SUM(total_cost_dollars) AS total_cost,
    ROUND(SUM(CASE WHEN tag_project IS NULL AND tag_cost_center IS NULL THEN total_cost_dollars ELSE 0 END) * 100.0 / SUM(total_cost_dollars), 1) AS untagged_pct,
    ROUND((100 - (SUM(CASE WHEN tag_project IS NULL AND tag_cost_center IS NULL THEN total_cost_dollars ELSE 0 END) * 100.0 / SUM(total_cost_dollars))), 1) AS tag_coverage_pct
FROM gold_cost_daily
WHERE usage_date >= DATE_SUB(CURRENT_DATE(), 30)
```

### Validation

- "What's our total cost this month?" → Returns $4.2M with 350% utilization status
- "Which tag drives most overspend?" → Project X at 68% of excess
- "Show group allocation status" → Data Science group RED (285% variance)
- "What's our tag coverage?" → ~75% coverage, 10% untagged

Add `genie_space_id` to `resources.json`.

---

## B. Dashboard — Cost & Usage Observability

**Skill to use**: `databricks-aibi-dashboards` — read `SKILLS/databricks-aibi-dashboards/SKILL.md` before implementing.

Create Dashboard: `Cost & Usage Observability Dashboard_8f1e6f`

Link the Genie space from section A.

### Why This Dashboard Works

A great Cost Observability dashboard answers 4 questions at a glance:
1. **What's the total?** (KPI counters vs budget)
2. **Where's the spike?** (timeline with variance)
3. **Who/What drove it?** (user/feature/group breakdowns)
4. **Are we over budget?** (allocation matrix with status)

This design earns its keep on:
- **Two pages**: Page 1 = Executive Overview (the glance); Page 2 = Deep Dive (by user/group/feature/tag)
- **Timeline selector** (Day/Week/Month/Quarter/Year) configurable via global filter
- **Allocation status badges** (GREEN/YELLOW/RED) that light up breaches immediately
- **Tag coverage KPI** that flags governance gaps
- **Clean theme** — no borders, white canvas, blue-to-warm gradient for cost signals

### Theme

```
canvasBackgroundColor: #F5F7FB
widgetBackgroundColor: #FFFFFF
widgetBorderColor: #FFFFFF (no visible border)
fontColor: #1F2530
selectionColor: #4F7CE3
visualizationColors: ["#094074", "#3C6997", "#5ADBFF", "#FFDD4A", "#FE9000", "#8B0000"]
```

**Semantic color pins:**
- **Budget breach / RED status** → `#8B0000` (dark red)
- **Warning / YELLOW status** → `#FFDD4A` (amber)
- **OK / GREEN status** → `#3C6997` (steel blue)
- **Project X tag** → `#FE9000` (orange — the hero anomaly)
- **Baseline** → `#094074` (deep navy)

### Global Filters (Left Panel — `PAGE_TYPE_GLOBAL_FILTERS`)

| Filter | Column | Datasets | Default |
|--------|--------|----------|---------|
| Date Range | `usage_date` | All | Last 90 days |
| Time Granularity | `time_granularity` (or computed) | gold_time_series_aggregates | Monthly |
| Feature Type | `feature_type` | gold_cost_daily, gold_feature_attribution | All |
| Compute Type | `compute_type` | gold_usage_trends | All |
| Group | `group_name` | gold_group_rollup, gold_user_attribution | All |
| Tag Project | `tag_project` | gold_tag_monitoring, gold_cost_daily | All |

---

### Page 1 — Executive Overview

Layout: 12-column grid. Top row = KPIs, middle = timeline trend, bottom = allocation matrix summary.

| Row (y) | x | w | h | Widget |
|---------|---|---|---|--------|
| 0 | 0 | 12 | 3 | `executive_title` (markdown) |
| 3 | 0 | 3 | 3 | `kpi_total_cost` |
| 3 | 3 | 3 | 3 | `kpi_vs_budget` |
| 3 | 6 | 3 | 3 | `kpi_untagged_pct` |
| 3 | 9 | 3 | 3 | `kpi_breach_count` |
| 6 | 0 | 12 | 6 | `cost_timeline` (line/area with forecast) |
| 12 | 0 | 7 | 5 | `top_project_bar` |
| 12 | 7 | 5 | 5 | `status_distribution` (pie) |
| 17 | 0 | 12 | 5 | `allocation_summary_table` |

#### **`executive_title` — Markdown (12-wide)**

Self-sufficient page header:
```
## Cost & Usage Executive Overview

Total spend: **$4.2M this month** (350% of $1.2M budget). Spike peaked 3 weeks ago. 
"Project X" tag accounts for **68% of excess** ($2.8M). AI/BI warehouse and Model 
Serving are the top cost drivers. 3 groups in RED status (budget breach).
```

#### **4 × Counter Widgets**

1. **`kpi_total_cost`** — "Total Cost This Month"
   - Source: `gold_cost_daily` (last 30 days)
   - `value.fieldName`: `SUM(total_cost_dollars)`
   - Format: `number-currency`, compact
   - Color: `#8B0000` (red — breach indicator)
   - Comparison: vs budget ($1.2M)
   - Sparkline: `period = usage_date`, aggregating daily

2. **`kpi_vs_budget`** — "Budget Utilization"
   - Source: `gold_cost_daily` JOIN `gold_allocations`
   - `value.fieldName`: calculated utilization %
   - Format: `number-percent`
   - Value: 350% (red)
   - Shows: 350% (BREACH)

3. **`kpi_untagged_pct`** — "Untagged Spend"
   - Source: `gold_tag_monitoring` (coverage view)
   - `value.fieldName`: `untagged_pct`
   - Format: `number-percent`
   - Value: ~10% (yellow — governance gap)

4. **`kpi_breach_count`** — "Groups in BREACH"
   - Source: `gold_allocations`
   - `value.fieldName`: `COUNT(*) WHERE status = 'RED'`
   - Format: number-plain
   - Value: 3 (top groups)

#### **`cost_timeline` — Line/Area with Forecast (12-wide)**

- Source: `gold_time_series_aggregates` or `gold_cost_daily` aggregated to week
- x = `usage_date` (weekly aggregation)
- y = `SUM(total_cost_dollars)` (actual cost)
- Optional forecast band using `AI_FORECAST`
- Color: `#094074` (navy baseline) with `#FE9000` (orange spike)
- **Vertical line annotation** at SPIKE_PEAK (-21d): label `"峰值: $4.2M"`
- Frame description: "Cost spiked 3 weeks ago at $4.2M. Vertical bar marks the peak. Decay visible since -14d."

#### **`top_project_bar` — Horizontal Bar (7-wide)**

- Source: `gold_tag_monitoring` or `gold_cost_daily` GROUP BY `tag_project`
- y = `tag_project`
- x = `SUM(total_cost_dollars)`
- Color: Project values with Project X pinned to `#FE9000`
- Sort: DESC
- Frame description: "Project X dominates at 68% of total cost."

#### **`status_distribution` — Pie/Donut (5-wide)**

- Source: `gold_allocations`
- `angle`: `SUM(consumed_dbu)` (weighted by consumption)
- `color`: `status` (RED/YELLOW/GREEN with semantic pins)
- Frame description: "Budget status: 3 RED, 5 YELLOW, 12 GREEN"

#### **`allocation_summary_table` — Table (12-wide)**

- Source: `gold_allocations`
- Columns: `entity_name`, `allocated_dbu`, `consumed_dbu_30d`, `utilization_pct`, `variance_pct`, `status`
- Sort: `variance_dbu` ASC (worst breaches first)
- `style.rules` for status column: color RED (BREACH), YELLOW (WARNING), GREEN (OK)
- Top 10 rows only

---

### Page 2 — Deep Dive (User/Group/Feature/Tag)

Layout: 12-column grid with tabs/sections for each dimension.

| Row (y) | x | w | h | Widget |
|---------|---|---|---|--------|
| 0 | 0 | 12 | 3 | `deeptive_title` (markdown) |
| 3 | 0 | 6 | 4 | `user_cost_rank` |
| 3 | 6 | 6 | 4 | `feature_cost_pie` |
| 7 | 0 | 6 | 5 | `group_feature_heatmap` |
| 7 | 6 | 6 | 5 | `tag_coverage_matrix` |
| 12 | 0 | 12 | 6 | `allocated_vs_used_matrix` |

#### **`deeptive_title` — Markdown**

```
## Deep Dive: Cost Attribution by User, Group, Feature, and Tag

Explore cost drivers across dimensions. Top 5 users drive 60% of spike. 
Data Science group leads at 72% of cost. Model Serving jumped from 10% 
to 25% during spike period.
```

#### **`user_cost_rank` — Horizontal Bar (6-wide)**

- Source: `gold_user_attribution`
- y = `user_email` (or `user_full_name`)
- x = `total_cost_90d`
- Color: `group_name` (with top 3 groups pinned)
- Sort: DESC
- Top 10 users

#### **`feature_cost_pie` — Pie/Donut (6-wide)**

- Source: `gold_feature_attribution`
- `angle`: `SUM(cost_dollars)`
- `color`: `feature_type`
- Frame description: "AI/BI and Model Serving dominate cost during spike."

#### **`group_feature_heatmap` — Heatmap/Pivot (6-wide)**

- Source: `gold_feature_attribution` aggregated to (group, feature)
- rows = `group_name`
- columns = `feature_type`
- cell = `SUM(cost_dollars)` with color scale
- Frame description: "Group × Feature cost intensity. Data Science × Model Serving is the hot cell."

#### **`tag_coverage_matrix` — Pivot/Table (6-wide)**

- Source: `gold_tag_monitoring` or derived coverage view
- rows = `tag_key`
- columns = coverage metrics
- cell = percentages with color scale
- Shows: governed_tag_pct, untagged_pct

#### **`allocated_vs_used_matrix` — Full Matrix Table (12-wide)**

- Source: `gold_allocations`
- Columns:
  - `entity_type` (user/group/tag)
  - `entity_name`
  - `allocated_dbu`
  - `consumed_dbu_30d`
  - `utilization_pct` (formatted %)
  - `variance_dbu`
  - `variance_pct` (formatted %)
  - `status` (colored badge)
- Sort: `variance_dbu` ASC (most under/over first)
- **Drill-down**: Click entity → filters other widgets on page
- Frame description: "Allocation matrix: RED = over budget, YELLOW = approaching, GREEN = OK. Drill into any row for details."

---

### Validation

Open the published dashboard and confirm:

1. **5-second test**: Exec readers see $4.2M, 350% budget utilization, Project X dominance immediately
2. **Timeline**: Line shows build-up → peak at -21d → decay, vertical annotation at peak
3. **Status badges**: RED cells light up for breach entities
4. **Filters**: Selecting a group/user filters allocation matrix correctly
5. **Heatmap**: Data Science × Model Serving cell is darkest
6. **Tag coverage**: Shows ~75% covered, 10% untagged

Add `dashboard_id` and `warehouse_id` to `resources.json`.

---

## Genie + Dashboard Integration

- **Link Genie space** to the dashboard via Lakeview's "Conversational analytics" setting
- **Embed "Ask Copilot"** button on Page 1 header for quick Genie handoff
- **Shared filters**: When user filters dashboard by date/group, Genie's context reflects that scope (if using Genie One integration)

---

**END OF SPECIFICATION**
