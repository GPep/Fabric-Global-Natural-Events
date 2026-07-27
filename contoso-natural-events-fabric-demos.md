# Contoso Global Natural Events — Microsoft Fabric Build Guide

> **Complete step-by-step instructions** to build a real-time global natural events monitoring system using Microsoft Fabric, Python, and Power BI.

---

## Table of Contents
1. [Prerequisites](#1-prerequisites)
2. [Infrastructure Setup](#2-infrastructure-setup)
3. [Data Ingestion Layer](#3-data-ingestion-layer)
4. [Lakehouse Design](#4-lakehouse-design)
5. [Transformation Notebooks](#5-transformation-notebooks)
6. [Real-Time Analytics](#6-real-time-analytics)
7. [Power BI Dashboard](#7-power-bi-dashboard)
8. [Testing & Validation](#8-testing--validation)
9. [Operations & Monitoring](#9-operations--monitoring)

---

## 1. Prerequisites

### Azure Requirements
- [ ] Azure subscription with Owner/Contributor access
- [ ] Microsoft Fabric enabled (trial or paid capacity)
- [ ] Azure CLI installed (`az --version` ≥ 2.50)
- [ ] PowerShell 7+ or Azure Cloud Shell

### API Keys (Free)
| API | Registration | Key Required? |
|-----|-------------|---------------|
| NASA EONET | None | ❌ No |
| USGS Earthquakes | None | ❌ No |
| NOAA Weather | None (User-Agent required) | ❌ No |
| GDACS | None | ❌ No |
| GFW/FIRMS | https://firms.modaps.eosdis.nasa.gov/api/ | ✅ Free key |
| OpenWeatherMap | https://openweathermap.org/api | ✅ Free tier (1000 calls/day) |

### Tools
- Python 3.10+
- Git
- VS Code (recommended)

---

## 2. Infrastructure Setup

### Step 2.1: Clone This Repository
```bash
git clone https://github.com/GPep/Fabric-Global-Natural-Events.git
cd Fabric-Global-Natural-Events
```

### Step 2.2: Configure Parameters
Edit `bicep/parameters.json` with your details:
```json
{
  "adminUpn": { "value": "your-email@company.com" },
  "principalId": { "value": "<your-azure-ad-object-id>" },
  "location": { "value": "uksouth" }
}
```

| Parameter | What it is | How to find it |
|-----------|-----------|----------------|
| `adminUpn` | Your Azure AD login email (User Principal Name). This person becomes the Fabric capacity administrator. | Your Microsoft login email, e.g. `jane.doe@contoso.com` |
| `principalId` | Your Azure AD Object ID (a GUID). Used to grant Key Vault access via RBAC. | Run: `az ad signed-in-user show --query id -o tsv` |
| `location` | Azure region for deployment | Use `uksouth`, `eastus`, or `westeurope` |

Find your Object ID:
```bash
az ad signed-in-user show --query id -o tsv
# Returns something like: 12345678-abcd-1234-ef56-789012345678
```

### Step 2.3: Deploy Infrastructure
```powershell
cd scripts
.\deploy_workspace.ps1 -ResourceGroupName "rg-contoso-natural-events" -Location "uksouth"
```

This deploys:
- ✅ Fabric Capacity (F2 for dev)
- ✅ Fabric Workspace with 3 Lakehouses (Bronze/Silver/Gold)
- ✅ Azure Key Vault (for API keys)
- ✅ Storage Account (staging)
- ✅ Application Insights (monitoring)

### Step 2.4: Store API Keys in Key Vault
```bash
VAULT_NAME=$(az keyvault list -g rg-contoso-natural-events --query "[0].name" -o tsv)

az keyvault secret set --vault-name $VAULT_NAME \
  --name "openweathermap-api-key" \
  --value "YOUR_OPENWEATHERMAP_KEY"

az keyvault secret set --vault-name $VAULT_NAME \
  --name "gfw-api-key" \
  --value "YOUR_GFW_KEY"
```

---

## 3. Data Ingestion Layer

### Step 3.1: Install Dependencies
```bash
cd ingestion
pip install -r requirements.txt
```

### Step 3.2: Configure Environment
```bash
# .env file (for local development)
export LAKEHOUSE_BRONZE_PATH="./output/bronze"
export KEY_VAULT_URL="https://your-vault.vault.azure.net/"
export OPENWEATHERMAP_API_KEY="your-key"
export GFW_API_KEY="your-key"
export MAX_RETRIES=3
export CONCURRENCY_LIMIT=3
```

### Step 3.3: Run Ingestion (Local Test)
```bash
python ingest_master.py
```

Expected output:
```
============================================================
Contoso Natural Events — Ingestion Orchestrator Starting
============================================================
[nasa_eonet] Starting (attempt 1/3)
[nasa_eonet] Complete: 47 records in 2.3s
[usgs_earthquakes] Starting (attempt 1/3)
[usgs_earthquakes] Complete: 156 records in 1.8s
[noaa_alerts] Starting (attempt 1/3)
[noaa_alerts] Complete: 89 records in 1.2s
[gdacs] Starting (attempt 1/3)
[gdacs] Complete: 12 records in 3.1s
============================================================
Ingestion Complete
  Total records: 304
  Duration: 4.5s
  Sources: ['nasa_eonet', 'usgs_earthquakes', 'noaa_alerts', 'gdacs']
============================================================
```

### Step 3.4: Upload to Fabric
1. Open your Fabric workspace in the browser
2. Navigate to the Bronze lakehouse
3. Upload the `ingestion/` folder to Lakehouse Files
4. Open notebook `01_ingest_bronze` and attach to the workspace

### Architecture: Connectors

| Connector | API | Data Type | Refresh |
|-----------|-----|-----------|---------|
| `nasa_eonet.py` | NASA EONET v3 | Multi-hazard events | 60 min |
| `usgs_earthquakes.py` | USGS FDSN | Earthquake GeoJSON | 5 min |
| `noaa_alerts.py` | NWS API | Weather alerts | 5 min |
| `gdacs.py` | GDACS RSS | Disaster alerts | 30 min |
| `gfw_fires.py` | GFW/FIRMS | Fire detections | 6 hours |
| `openweathermap.py` | OWM One Call | City weather alerts | 60 min |

---

## 4. Lakehouse Design

### Bronze Layer (Raw)
- **Purpose:** Store raw API responses exactly as received
- **Format:** Delta tables, append-only
- **Partition:** By `ingestion_date`
- **Retention:** 90 days

Each table mirrors the source API schema plus provenance columns:
- `_raw_payload` — Full JSON for audit
- `_ingestion_timestamp` — When we fetched it
- `_ingestion_date` — Date partition key
- `_source_api` — Which connector wrote it

### Silver Layer (Cleaned)
- **Purpose:** Normalized, deduplicated, enriched data
- **Format:** Delta tables with merge/upsert
- **Key table:** `events_unified` — all events in one schema

Normalization rules:
- All events get: `event_id`, `event_category`, `severity_level`, `lat/lon`
- Severity mapped to: `low`, `moderate`, `high`, `extreme`
- Deduplication via SHA-256 composite key

### Gold Layer (Analytics)
- **Purpose:** Star schema for Power BI
- **Tables:** 1 fact + 5 dimensions + 2 aggregations
- **Optimized for:** DirectLake and Import modes

---

## 5. Transformation Notebooks

### Step 5.1: Run Bronze → Silver
Open `notebooks/02_transform_silver.ipynb` in Fabric and run all cells.

**What it does:**
1. Reads all 6 Bronze tables
2. Normalizes to unified schema (30+ columns)
3. Maps severity levels per source
4. Deduplicates by composite key
5. Writes to Silver with merge/upsert

### Step 5.2: Run Silver → Gold
Open `notebooks/03_aggregate_gold.ipynb` and run all cells.

**What it does:**
1. Creates dimension tables (date, category, severity, source, geography)
2. Builds fact_events with surrogate keys
3. Creates `agg_daily_summary` for dashboard performance
4. Verifies all Gold tables

### Step 5.3: Schedule Pipeline
Import `pipelines/fabric_pipeline_definitions.json` into Fabric:
1. Workspace → New → Data Pipeline
2. Configure activities to point to your notebooks
3. Set schedule trigger (every 15 minutes)

---

## 6. Real-Time Analytics

### Step 6.1: Enable Change Data Feed
Run the first cell of `notebooks/04_realtime_aggregation.ipynb` to enable CDC on Silver.

### Step 6.2: Start Streaming
Run the streaming query cell — it will process changes every 5 minutes and refresh `agg_realtime_active`.

### Step 6.3: Verify
```python
# Check active events count
df = spark.read.format("delta").load(f"{GOLD_PATH}/agg_realtime_active")
print(f"Active events: {df.count()}")
df.groupBy("event_category").count().show()
```

---

## 7. Power BI Dashboard

### Step 7.1: Connect to Gold Lakehouse
1. Open Power BI Desktop (or Fabric Power BI)
2. Get Data → Microsoft Fabric → Lakehouse
3. Connect to `lh_gold` in your workspace
4. Select tables: `fact_events`, `dim_*`, `agg_*`

### Step 7.2: Create Relationships
| From | To | Key |
|------|----|-----|
| fact_events.date_key | dim_date.date_key | Many:1 |
| fact_events.category_key | dim_category.category_key | Many:1 |
| fact_events.severity_key | dim_severity.severity_key | Many:1 |
| fact_events.source_key | dim_source.source_key | Many:1 |

### Step 7.3: Add DAX Measures
Copy measures from `powerbi/measures.dax` into your model. Key measures:
- `Total Events`, `Active Events`, `Events Today`
- `Severity Index`, `Events Trend % (WoW)`
- `Population at Risk (Active)`
- `Alert Status` (conditional formatting)

### Step 7.4: Build Report Pages
Follow the layout in `powerbi/PowerBI-specs.md`:
1. **Executive Dashboard** — KPIs, world map, trend line
2. **Detailed Analysis** — Filterable table, severity distribution
3. **Geographic Deep-Dive** — Multi-layer map, continental breakdown
4. **Real-Time Operations** — Live feed, source health

---

## 8. Testing & Validation

### Run Unit Tests
```bash
cd ingestion
python -m pytest tests/ -v
```

### Validate End-to-End
1. Run ingestion: `python ingest_master.py`
2. Check Bronze output files exist in `./output/bronze/`
3. Run notebooks 02, 03, 04 in sequence
4. Verify Gold tables have expected row counts
5. Refresh Power BI and confirm visuals load

### Sample Data
Use files in `sample-data/` for offline testing without API calls.

---

## 9. Operations & Monitoring

### Daily Checks
- [ ] Pipeline ran successfully (check Fabric Monitor)
- [ ] All 6 sources reporting (check `dim_source` freshness)
- [ ] No extreme events missed (compare with public feeds)
- [ ] Power BI dataset refreshed

### Alerts to Configure
1. Pipeline failure → email ops team
2. Data freshness > 30 min → Teams notification
3. Extreme event detected → push notification
4. Capacity utilization > 80% → scaling alert

### Cost Management
- Pause Fabric capacity when not in use (dev environment)
- See `COSTS.md` for full cost breakdown and optimization tips
- Set Azure budget alerts at 80% threshold

---

## Quick Reference

| Component | Path | Purpose |
|-----------|------|---------|
| Bicep IaC | `bicep/` | Infrastructure as Code |
| Deploy script | `scripts/deploy_workspace.ps1` | One-click deployment |
| Connectors | `ingestion/connectors/` | 6 API connectors |
| Orchestrator | `ingestion/ingest_master.py` | Scheduling & retry |
| Schemas | `lakehouse/` | Bronze/Silver/Gold YAML |
| Notebooks | `notebooks/` | Spark transformations |
| Pipeline | `pipelines/` | Fabric pipeline config |
| Power BI | `powerbi/` | Report specs + DAX |
| Architecture | `diagrams/architecture.mmd` | Mermaid diagram |
| Sample data | `sample-data/` | Test datasets |
| Tests | `ingestion/tests/` | Unit tests |
| Costs | `COSTS.md` | Budget planning |
| Troubleshooting | `troubleshooting.md` | Common issues |
