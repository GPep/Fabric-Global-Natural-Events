# Contoso Global Natural Events — Troubleshooting & Architecture Guide

## Architecture Overview

The system follows a **medallion architecture** (Bronze → Silver → Gold) in Microsoft Fabric:

```
External APIs → Python Orchestrator → Bronze (raw) → Silver (cleaned) → Gold (star schema) → Power BI
```

See `diagrams/architecture.mmd` for the full Mermaid diagram.

---

## Common Issues & Resolution

### 1. Ingestion Failures

#### Symptom: Connector returns 0 records
**Cause:** API rate limiting or temporary outage  
**Resolution:**
1. Check connector logs for HTTP status codes
2. Verify API key validity in Key Vault
3. Increase `MAX_RETRIES` environment variable
4. Check API status pages:
   - NASA EONET: https://eonet.gsfc.nasa.gov/
   - USGS: https://earthquake.usgs.gov/
   - NOAA: https://www.weather.gov/
   - GDACS: https://www.gdacs.org/

#### Symptom: `aiohttp.ClientConnectorError`
**Cause:** Network connectivity or DNS resolution failure  
**Resolution:**
1. Verify outbound internet access from Fabric workspace
2. Check if APIs require allowlisting (GDACS XML feed may be blocked by firewalls)
3. Test with `curl` from the Fabric notebook environment

#### Symptom: Key Vault access denied
**Cause:** Missing RBAC role assignment  
**Resolution:**
```bash
az role assignment create \
  --assignee <principal-id> \
  --role "Key Vault Secrets User" \
  --scope /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.KeyVault/vaults/<vault>
```

---

### 2. Transformation Failures

#### Symptom: `AnalysisException: Table not found`
**Cause:** Bronze table hasn't been created yet (first run)  
**Resolution:**
1. Run notebook `01_ingest_bronze` first
2. Verify lakehouse path in notebook matches deployed workspace
3. Check that Delta tables exist: `spark.catalog.listTables()`

#### Symptom: Schema mismatch during merge
**Cause:** API response format changed  
**Resolution:**
1. Enable `mergeSchema` option: `.option("mergeSchema", "true")`
2. Check Bronze raw payload for schema changes
3. Update Silver transformation logic to handle new fields

#### Symptom: Out of memory in Spark
**Cause:** Processing too much data in single batch  
**Resolution:**
1. Add date filter to Bronze reads: `.filter(F.col("_ingestion_date") >= "2024-01-01")`
2. Increase Spark pool size in Fabric capacity settings
3. Partition large writes: `.repartition(10)`

---

### 3. Real-Time Aggregation Issues

#### Symptom: Streaming query fails immediately
**Cause:** Change Data Feed not enabled on Silver table  
**Resolution:**
```sql
ALTER TABLE delta.`<silver_path>/events_unified`
SET TBLPROPERTIES (delta.enableChangeDataFeed = true)
```

#### Symptom: Active events not refreshing
**Cause:** Streaming checkpoint corrupted  
**Resolution:**
1. Delete checkpoint folder: `dbutils.fs.rm(CHECKPOINT_PATH, recurse=True)`
2. Restart streaming query from latest version

---

### 4. Power BI Issues

#### Symptom: DirectLake mode not available
**Cause:** Dataset too large or unsupported column types  
**Resolution:**
1. Verify Gold tables use supported Delta types
2. Reduce table size with incremental refresh
3. Fall back to Import mode for large historical tables

#### Symptom: Measures return blank
**Cause:** Missing relationships between fact and dimension tables  
**Resolution:**
1. Verify `date_key`, `category_key`, `severity_key` foreign keys exist in fact_events
2. Create relationships in Power BI model view
3. Ensure dimension tables are loaded (check notebook `03_aggregate_gold`)

---

### 5. Deployment Issues

#### Symptom: Bicep deployment fails — capacity not available
**Cause:** Fabric capacity SKU not available in selected region  
**Resolution:**
1. Check available regions: `az provider show -n Microsoft.Fabric --query "resourceTypes[?resourceType=='capacities'].locations"`
2. Try alternative regions: uksouth, eastus, westeurope
3. Use F2 SKU for dev/test (cheapest option)

#### Symptom: `The subscription is not registered to use namespace 'Microsoft.Fabric'`
**Resolution:**
```bash
az provider register --namespace Microsoft.Fabric
az provider show -n Microsoft.Fabric --query registrationState
# Wait until "Registered"
```

---

## Performance Tuning

### Ingestion Optimization
| Setting | Dev | Production |
|---------|-----|-----------|
| CONCURRENCY_LIMIT | 2 | 5 |
| MAX_RETRIES | 2 | 3 |
| BATCH_SIZE | 500 | 5000 |
| REQUEST_TIMEOUT | 30s | 60s |

### Spark Performance
| Optimization | How |
|-------------|-----|
| Z-ordering | `OPTIMIZE table ZORDER BY (latitude, longitude)` |
| Partition pruning | Partition by `event_date` and `event_category` |
| Caching | `spark.catalog.cacheTable("events_unified")` for repeated reads |
| Vacuum | `VACUUM table RETAIN 168 HOURS` weekly |

### Power BI Performance
| Technique | When |
|-----------|------|
| Aggregations table | Visuals that don't need event-level detail |
| DirectLake | Small, frequently refreshed tables (agg_realtime_active) |
| Import mode | Large historical tables with incremental refresh |
| Composite model | Combine DirectLake + Import in same report |

---

## Monitoring & Alerting

### Key Metrics to Monitor
1. **Ingestion latency** — time from API call to Bronze write
2. **Record throughput** — records/minute per source
3. **Error rate** — failed connector runs / total runs
4. **Data freshness** — age of newest record in Gold
5. **Pipeline duration** — end-to-end pipeline time

### App Insights Queries (KQL)
```kusto
// Ingestion errors in last 24 hours
traces
| where timestamp > ago(24h)
| where message contains "failed" and customDimensions.source == "ingestion"
| summarize count() by bin(timestamp, 1h), tostring(customDimensions.connector)
| render timechart

// Average ingestion duration by connector
customMetrics
| where timestamp > ago(7d)
| where name == "connector_duration"
| summarize avg(value) by tostring(customDimensions.connector)
| render barchart
```

---

## Data Quality Checks

Run these SQL checks after each pipeline run:

```sql
-- Check for null coordinates in Silver
SELECT COUNT(*) as null_coords
FROM events_unified
WHERE latitude IS NULL OR longitude IS NULL;

-- Check for duplicate events
SELECT _dedup_key, COUNT(*) as dupes
FROM events_unified
GROUP BY _dedup_key
HAVING COUNT(*) > 1;

-- Check data freshness (should be < 15 minutes)
SELECT source_api,
       MAX(_processed_timestamp) as latest,
       DATEDIFF(MINUTE, MAX(_processed_timestamp), GETDATE()) as age_minutes
FROM events_unified
GROUP BY source_api;

-- Validate severity distribution
SELECT severity_level, COUNT(*) as count,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 1) as pct
FROM events_unified
GROUP BY severity_level;
```

---

## Disaster Recovery

| Component | Strategy | RPO | RTO |
|-----------|----------|-----|-----|
| Bronze data | Re-ingest from APIs | 0 (append-only) | 30 min |
| Silver/Gold | Rebuild from Bronze | 0 | 1 hour |
| Key Vault | Soft-delete enabled | 0 | 5 min |
| Power BI | Redeploy from spec | N/A | 30 min |
| Fabric workspace | Bicep redeploy | N/A | 15 min |
