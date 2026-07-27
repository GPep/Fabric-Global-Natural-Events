# Contoso Global Natural Events — Microsoft Fabric Reference Implementation

[![Architecture](https://img.shields.io/badge/Architecture-Medallion%20(Bronze→Silver→Gold)-blue)](diagrams/architecture.mmd)
[![APIs](https://img.shields.io/badge/Data%20Sources-6%20Free%20APIs-green)](contoso-natural-events-fabric-demos.md#3-data-ingestion-layer)
[![Fabric](https://img.shields.io/badge/Platform-Microsoft%20Fabric-purple)](https://www.microsoft.com/microsoft-fabric)

A production-ready reference implementation for real-time global natural events monitoring using Microsoft Fabric. Ingests data from 6 free APIs, processes through a medallion lakehouse architecture, and surfaces insights via Power BI.

---

## 🌍 What This Does

Monitors **earthquakes, wildfires, floods, storms, volcanoes, and severe weather** worldwide by combining data from:

| Source | Coverage | Update Frequency |
|--------|----------|-----------------|
| NASA EONET | Global multi-hazard | Hourly |
| USGS Earthquakes | Global M2.5+ | Every 5 min |
| NOAA Alerts | US weather | Every 5 min |
| GDACS | Global disasters | Every 30 min |
| GFW/FIRMS | Satellite fires | Every 6 hours |
| OpenWeatherMap | 20 major cities | Hourly |

---

## 🏗️ Architecture

```mermaid
graph LR
    A[6 APIs] --> B[Python Orchestrator]
    B --> C[Bronze<br/>Raw Data]
    C --> D[Silver<br/>Normalized]
    D --> E[Gold<br/>Star Schema]
    E --> F[Power BI]
```

Full diagram: [`diagrams/architecture.mmd`](diagrams/architecture.mmd)

---

## 📁 Repository Structure

```
├── bicep/                          # Infrastructure as Code
│   ├── workspace.bicep             # Fabric workspace + lakehouses
│   ├── capacity.bicep              # Fabric capacity
│   ├── resources.bicep             # Key Vault, Storage, App Insights
│   └── parameters.json            # Deployment parameters
│
├── ingestion/                      # Data ingestion layer
│   ├── ingest_master.py           # Orchestrator (async, retry)
│   ├── connectors/                # API connectors
│   │   ├── __init__.py            # Base connector class
│   │   ├── nasa_eonet.py
│   │   ├── usgs_earthquakes.py
│   │   ├── noaa_alerts.py
│   │   ├── gdacs.py
│   │   ├── gfw_fires.py
│   │   └── openweathermap.py
│   ├── tests/                     # Unit tests
│   │   └── test_connectors.py
│   └── requirements.txt
│
├── lakehouse/                      # Schema definitions
│   ├── schema_bronze.yaml         # Raw data schemas
│   ├── schema_silver.yaml         # Normalized schemas
│   └── schema_gold.yaml           # Star schema (fact + dims)
│
├── notebooks/                      # Fabric notebooks
│   ├── 01_ingest_bronze.ipynb     # API → Bronze
│   ├── 02_transform_silver.ipynb  # Bronze → Silver
│   ├── 03_aggregate_gold.ipynb    # Silver → Gold
│   └── 04_realtime_aggregation.ipynb  # Streaming refresh
│
├── pipelines/                      # Orchestration
│   └── fabric_pipeline_definitions.json
│
├── powerbi/                        # Business Intelligence
│   ├── PowerBI-specs.md           # Report layout & design
│   └── measures.dax               # DAX formulas
│
├── diagrams/                       # Architecture
│   └── architecture.mmd           # Mermaid diagram
│
├── sample-data/                    # Test datasets
│   ├── nasa_eonet_sample.json
│   ├── usgs_earthquakes_sample.json
│   └── noaa_alerts_sample.json
│
├── scripts/                        # Deployment helpers
│   └── deploy_workspace.ps1
│
├── contoso-natural-events-fabric-demos.md  # 📖 Master build guide
├── troubleshooting.md              # Common issues & fixes
├── COSTS.md                        # Cost breakdown & optimization
└── README.md                       # This file
```

---

## 🚀 Quick Start

### 1. Deploy Infrastructure
```powershell
# Edit bicep/parameters.json with your details, then:
cd scripts
.\deploy_workspace.ps1 -ResourceGroupName "rg-contoso-natural-events"
```

### 2. Run Ingestion
```bash
cd ingestion
pip install -r requirements.txt
python ingest_master.py
```

### 3. Transform Data
Run notebooks 01–04 in sequence in your Fabric workspace.

### 4. Build Dashboard
Connect Power BI to Gold lakehouse and apply measures from `powerbi/measures.dax`.

---

## 📖 Full Build Guide

**[→ contoso-natural-events-fabric-demos.md](contoso-natural-events-fabric-demos.md)**

Step-by-step instructions covering:
- Infrastructure deployment
- API configuration
- Notebook execution
- Pipeline scheduling
- Power BI report creation

---

## 💰 Cost Estimate

| Environment | Monthly Cost |
|-------------|-------------|
| Dev (F2, paused) | ~$8/month |
| Dev (F2, active) | ~$270/month |
| Production (F64) | ~$8,480/month |

All 6 APIs are **free** within their rate limits. See [COSTS.md](COSTS.md) for details.

---

## 🔧 Troubleshooting

See [troubleshooting.md](troubleshooting.md) for:
- Common deployment errors
- Ingestion failure resolution
- Spark performance tuning
- Power BI connectivity issues

---

## License

This reference implementation is provided as-is for educational and demonstration purposes.
