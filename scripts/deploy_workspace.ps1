# ==============================================================================
# Contoso Global Natural Events — Deployment Script
# Deploys Fabric capacity, workspace, and supporting Azure resources
# ==============================================================================

param(
    [Parameter(Mandatory = $true)]
    [string]$ResourceGroupName,

    [Parameter(Mandatory = $false)]
    [string]$Location = "uksouth",

    [Parameter(Mandatory = $false)]
    [string]$ParameterFile = "../bicep/parameters.json",

    [Parameter(Mandatory = $false)]
    [switch]$WhatIf
)

$ErrorActionPreference = "Stop"

Write-Host "============================================" -ForegroundColor Cyan
Write-Host " Contoso Natural Events — Fabric Deployment" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan

# Verify Azure CLI login
$account = az account show 2>$null | ConvertFrom-Json
if (-not $account) {
    Write-Error "Not logged into Azure CLI. Run 'az login' first."
    exit 1
}
Write-Host "Deploying as: $($account.user.name)" -ForegroundColor Green
Write-Host "Subscription: $($account.name) ($($account.id))" -ForegroundColor Green

# Create resource group if it doesn't exist
Write-Host "`n[1/4] Ensuring resource group '$ResourceGroupName' exists..." -ForegroundColor Yellow
az group create --name $ResourceGroupName --location $Location --output none

# Deploy Fabric Capacity
Write-Host "[2/4] Deploying Fabric capacity..." -ForegroundColor Yellow
$capacityArgs = @(
    "deployment", "group", "create",
    "--resource-group", $ResourceGroupName,
    "--template-file", "../bicep/capacity.bicep",
    "--parameters", $ParameterFile,
    "--name", "capacity-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
)
if ($WhatIf) { $capacityArgs += "--what-if" }
$capacityResult = az @capacityArgs | ConvertFrom-Json
$capacityId = $capacityResult.properties.outputs.capacityId.value
Write-Host "  Capacity ID: $capacityId" -ForegroundColor DarkGray

# Deploy Supporting Resources (Key Vault, Storage, App Insights)
Write-Host "[3/4] Deploying supporting resources..." -ForegroundColor Yellow
$resourceArgs = @(
    "deployment", "group", "create",
    "--resource-group", $ResourceGroupName,
    "--template-file", "../bicep/resources.bicep",
    "--parameters", $ParameterFile,
    "--name", "resources-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
)
if ($WhatIf) { $resourceArgs += "--what-if" }
az @resourceArgs | Out-Null

# Deploy Fabric Workspace
Write-Host "[4/4] Deploying Fabric workspace with lakehouses..." -ForegroundColor Yellow
$workspaceArgs = @(
    "deployment", "group", "create",
    "--resource-group", $ResourceGroupName,
    "--template-file", "../bicep/workspace.bicep",
    "--parameters", $ParameterFile,
    "--parameters", "capacityId=$capacityId",
    "--name", "workspace-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
)
if ($WhatIf) { $workspaceArgs += "--what-if" }
az @workspaceArgs | Out-Null

Write-Host "`n============================================" -ForegroundColor Green
Write-Host " Deployment Complete!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host "Next steps:"
Write-Host "  1. Store API keys in Key Vault"
Write-Host "  2. Run ingestion scripts"
Write-Host "  3. Execute transformation notebooks"
Write-Host "  4. Connect Power BI to Gold lakehouse"
