// ============================================================================
// Contoso Global Natural Events — Fabric Workspace Bicep Template
// Deploys: Microsoft Fabric workspace with lakehouse, notebooks, and pipelines
// ============================================================================

@description('Name of the Fabric workspace')
param workspaceName string = 'contoso-natural-events'

@description('Azure region for deployment')
param location string = resourceGroup().location

@description('Fabric capacity ID to associate with workspace')
param capacityId string

@description('Tags applied to all resources')
param tags object = {
  project: 'contoso-natural-events'
  environment: 'dev'
  managedBy: 'bicep'
}

// ---------------------------------------------------------------------------
// Fabric Workspace
// ---------------------------------------------------------------------------
resource fabricWorkspace 'Microsoft.Fabric/workspaces@2023-11-01' = {
  name: workspaceName
  location: location
  tags: tags
  properties: {
    capacityId: capacityId
    displayName: 'Contoso Global Natural Events'
    description: 'Real-time global natural events monitoring - Bronze/Silver/Gold lakehouse architecture'
  }
}

// ---------------------------------------------------------------------------
// Lakehouse (Bronze Layer)
// ---------------------------------------------------------------------------
resource lakehouseBronze 'Microsoft.Fabric/workspaces/lakehouses@2023-11-01' = {
  parent: fabricWorkspace
  name: 'lh_bronze'
  properties: {
    displayName: 'Bronze - Raw Events'
    description: 'Raw ingested data from 6 APIs: NASA EONET, USGS, NOAA, GDACS, GFW, OpenWeatherMap'
  }
}

// ---------------------------------------------------------------------------
// Lakehouse (Silver Layer)
// ---------------------------------------------------------------------------
resource lakehouseSilver 'Microsoft.Fabric/workspaces/lakehouses@2023-11-01' = {
  parent: fabricWorkspace
  name: 'lh_silver'
  properties: {
    displayName: 'Silver - Cleaned Events'
    description: 'Normalized, deduplicated, and enriched event data'
  }
}

// ---------------------------------------------------------------------------
// Lakehouse (Gold Layer)
// ---------------------------------------------------------------------------
resource lakehouseGold 'Microsoft.Fabric/workspaces/lakehouses@2023-11-01' = {
  parent: fabricWorkspace
  name: 'lh_gold'
  properties: {
    displayName: 'Gold - Analytics'
    description: 'Aggregated, business-ready tables for Power BI and reporting'
  }
}

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------
output workspaceId string = fabricWorkspace.id
output workspaceName string = fabricWorkspace.name
output bronzeLakehouseId string = lakehouseBronze.id
output silverLakehouseId string = lakehouseSilver.id
output goldLakehouseId string = lakehouseGold.id
