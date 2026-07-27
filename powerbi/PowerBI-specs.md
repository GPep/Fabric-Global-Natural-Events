# Power BI Report Specification — Contoso Global Natural Events

## Report Overview
**Name:** Global Natural Events Monitor  
**Dataset Mode:** DirectQuery (for real-time) + Import (for historical aggregations)  
**Refresh:** 5-minute auto-refresh on active events; daily refresh on historical  
**Target Audience:** Operations center analysts, executive leadership, data engineers

---

## Page 1: Executive Dashboard (Landing Page)

### Layout
- **Top Bar:** KPI cards (4 across)
- **Center:** World map with event pins (bubble map)
- **Bottom Left:** Event trend line chart (30-day)
- **Bottom Right:** Category donut chart

### Visuals

| Visual | Type | Data Source | Notes |
|--------|------|-------------|-------|
| Active Events | Card | agg_realtime_active | COUNT(*) |
| Extreme Severity | Card | agg_realtime_active | COUNT WHERE severity_level='extreme' |
| Events Today | Card | fact_events | COUNT WHERE date_key = TODAY |
| Data Sources Active | Card | dim_source | COUNT(*) |
| Global Event Map | Map | agg_realtime_active | Lat/Lon bubbles, size=severity_value, color=category |
| 30-Day Trend | Line Chart | agg_daily_summary | X=summary_date, Y=event_count, Legend=event_category |
| Events by Category | Donut | fact_events | Values=COUNT, Legend=category_name |

---

## Page 2: Detailed Event Analysis

### Layout
- **Top:** Filters bar (date range, category, severity, continent)
- **Center:** Table with drill-through
- **Right Panel:** Event details card (selected event)

### Visuals

| Visual | Type | Data Source |
|--------|------|-------------|
| Event Table | Matrix | fact_events + dims |
| Severity Distribution | Bar Chart | fact_events grouped by severity_level |
| Timeline | Area Chart | fact_events by event_start (hourly bins) |
| Top Countries | Bar Chart | agg_daily_summary by country_code |

---

## Page 3: Geographic Deep-Dive

### Layout
- **Full-page ArcGIS/Mapbox map** with layers per category
- **Side panel:** Country summary table

### Visuals

| Visual | Type | Data Source |
|--------|------|-------------|
| Multi-layer Map | Filled Map + Bubbles | fact_events, dim_geography |
| Continental Breakdown | Stacked Bar | agg_daily_summary by continent |
| Country Leaderboard | Table | agg_daily_summary by country |

---

## Page 4: Real-Time Operations

### Layout
- **Live feed** of active events (auto-refreshing table)
- **Status indicators** per data source
- **Alerting thresholds** visual

### Visuals

| Visual | Type | Data Source |
|--------|------|-------------|
| Active Events Feed | Table (auto-refresh) | agg_realtime_active |
| Source Health | Card per source | Custom health check |
| Severity Heatmap | Heatmap (hour × day) | fact_events |

---

## DAX Measures

See `measures.dax` for complete DAX formulas.

### Key Measures Summary

| Measure | Purpose |
|---------|---------|
| Total Events | Count of all events |
| Active Events | Currently active count |
| Avg Severity | Average severity_value |
| Events Trend % | Week-over-week change |
| Severity Index | Weighted composite score |
| Population at Risk | Sum of population_affected for active events |
| Days Since Last Extreme | Days since most recent extreme event |

---

## Filters & Slicers

| Filter | Field | Default |
|--------|-------|---------|
| Date Range | dim_date.full_date | Last 30 days |
| Category | dim_category.category_name | All |
| Severity | dim_severity.severity_level | All |
| Continent | dim_geography.continent | All |
| Source | dim_source.source_name | All |
| Active Only | fact_events.is_active | Off |

---

## Color Theme

```json
{
  "name": "Contoso Natural Events",
  "dataColors": [
    "#E74C3C",
    "#3498DB",
    "#F39C12",
    "#9B59B6",
    "#27AE60",
    "#E67E22",
    "#1ABC9C"
  ],
  "background": "#1A1A2E",
  "foreground": "#FFFFFF",
  "tableAccent": "#3498DB"
}
```

---

## Row-Level Security (RLS)

| Role | Filter | Description |
|------|--------|-------------|
| Regional Analyst | continent = [UserContinent] | See only events in assigned continent |
| Global Viewer | None | Full access to all data |
| Operations | is_active = TRUE | Only active events |

---

## Performance Optimization

1. **Aggregations:** Use `agg_daily_summary` for visuals that don't need event-level detail
2. **DirectQuery:** Only for `agg_realtime_active` (small table, fresh data)
3. **Composite Model:** Import historical + DirectQuery real-time
4. **Incremental Refresh:** Configure on `fact_events` with 90-day rolling window
