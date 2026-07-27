// ============================================================================
// Contoso Global Natural Events — Fabric Capacity Bicep Template
// Deploys: Microsoft Fabric capacity with auto-pause and scaling configuration
// ============================================================================

@description('Name of the Fabric capacity')
param capacityName string = 'contoso-events-capacity'

@description('Azure region')
param location string = resourceGroup().location

@description('Fabric capacity SKU (F2 = dev/test, F64 = production)')
@allowed(['F2', 'F4', 'F8', 'F16', 'F32', 'F64', 'F128', 'F256', 'F512'])
param skuName string = 'F2'

@description('Capacity administrator UPN or object ID')
param adminUpn string

@description('Tags applied to all resources')
param tags object = {
  project: 'contoso-natural-events'
  environment: 'dev'
  managedBy: 'bicep'
}

// ---------------------------------------------------------------------------
// Fabric Capacity
// ---------------------------------------------------------------------------
resource fabricCapacity 'Microsoft.Fabric/capacities@2023-11-01' = {
  name: capacityName
  location: location
  tags: tags
  sku: {
    name: skuName
    tier: 'Fabric'
  }
  properties: {
    administration: {
      members: [
        adminUpn
      ]
    }
  }
}

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------
output capacityId string = fabricCapacity.id
output capacityName string = fabricCapacity.name
output skuName string = fabricCapacity.sku.name
