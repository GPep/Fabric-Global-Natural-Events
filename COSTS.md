# Contoso Global Natural Events — Cost Breakdown & Optimization

## Estimated Monthly Costs

### Development / PoC Environment

| Resource | SKU | Monthly Cost (USD) | Notes |
|----------|-----|-------------------|-------|
| Fabric Capacity | F2 | ~$263 | Pause when not in use → $0 |
| Key Vault | Standard | ~$0.50 | 6 secrets, minimal operations |
| Storage Account | Standard LRS | ~$2 | < 1 GB staging data |
| App Insights | Pay-as-you-go | ~$5 | < 5 GB/month ingestion |
| **Total (active)** | | **~$270/month** | |
| **Total (paused capacity)** | | **~$8/month** | Capacity paused except during use |

### Production Environment

| Resource | SKU | Monthly Cost (USD) | Notes |
|----------|-----|-------------------|-------|
| Fabric Capacity | F64 | ~$8,429 | 24/7 for real-time workloads |
| Key Vault | Standard | ~$1 | Higher operation count |
| Storage Account | Standard LRS | ~$10 | 10-50 GB staging |
| App Insights | Pay-as-you-go | ~$25 | Higher telemetry volume |
| Log Analytics | Per-GB | ~$15 | Diagnostic logs |
| **Total** | | **~$8,480/month** | |

---

## Cost Optimization Strategies

### 1. Capacity Management (Biggest Savings)

| Strategy | Savings | How |
|----------|---------|-----|
| **Auto-pause capacity** | 50-90% | Pause F2 when idle; use Azure Automation runbook |
| **Right-size SKU** | Variable | Start F2, upgrade to F4/F8 as needed |
| **Reserved capacity** | 40% | 1-year commitment on production F64 |
| **Spot/burst** | 30% | Use burstable capacity for batch workloads |

**Auto-pause script:**
```powershell
# Pause Fabric capacity on schedule (e.g., nights/weekends)
az fabric capacity suspend --resource-group $RG --capacity-name $CAP
# Resume
az fabric capacity resume --resource-group $RG --capacity-name $CAP
```

### 2. Data Storage Optimization

| Strategy | Savings | How |
|----------|---------|-----|
| **Bronze retention** | 30% storage | Delete raw data older than 90 days |
| **Delta VACUUM** | 20% storage | Remove old file versions weekly |
| **Z-ORDER** | Faster queries | Reduces CU consumption per query |
| **Partition pruning** | 50% CU | Query only relevant date partitions |

### 3. Ingestion Optimization

| Strategy | Impact |
|----------|--------|
| Reduce polling frequency | 5 min → 15 min saves 66% of API calls |
| Skip unchanged data | Compare ETags/Last-Modified headers |
| Batch small APIs | Combine GDACS + EONET into single job |
| Cache responses | Local cache for unchanged data |

### 4. Power BI Optimization

| Strategy | Impact |
|----------|--------|
| Use aggregation tables | 90% fewer CU for dashboard queries |
| Import over DirectQuery | Lower capacity utilization |
| Incremental refresh | Only process new data |
| Reduce refresh frequency | 15 min → 1 hour for historical |

---

## API Rate Limits & Free Tier Usage

| API | Rate Limit | Free Tier | Cost if Exceeded |
|-----|-----------|-----------|-----------------|
| NASA EONET | 1000 req/hour | Unlimited | N/A (free) |
| USGS | 20 req/second | Unlimited | N/A (free) |
| NOAA | 5 req/second | Unlimited, User-Agent required | N/A (free) |
| GDACS | No official limit | Unlimited | N/A (free) |
| GFW/FIRMS | 500 req/day (basic) | Basic tier free | $0 with rate limiting |
| OpenWeatherMap | 1000 calls/day (free) | Free tier | $0.0015/call over limit |

**Total API cost:** $0/month (all within free tiers at 15-min polling)

---

## Scaling Guidance

| Workload | F2 (Dev) | F8 (Team) | F64 (Production) |
|----------|----------|-----------|-------------------|
| Concurrent notebooks | 1 | 4 | 32 |
| Max data per day | 1 GB | 10 GB | 100 GB+ |
| Pipeline runs/day | 96 (15-min) | 288 (5-min) | 1440 (1-min) |
| Power BI users | 5 | 25 | 500+ |
| Streaming latency | N/A | 5 min | 1 min |

---

## Budget Alerts (Recommended)

Set up Azure Cost Management alerts:

```bash
# Alert at 80% of monthly budget
az consumption budget create \
  --budget-name "fabric-natural-events" \
  --amount 300 \
  --time-grain Monthly \
  --category Cost \
  --resource-group "rg-contoso-events" \
  --notifications "{\"actual_80\":{\"enabled\":true,\"threshold\":80,\"contactEmails\":[\"team@contoso.com\"]}}"
```
