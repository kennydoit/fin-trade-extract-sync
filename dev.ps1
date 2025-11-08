# PowerShell script for managing the fin-trade-extract-sync project with uv
# Usage: .\dev.ps1 <command>

param(
    [Parameter(Position=0)]
    [string]$Command = "help"
)

function Show-Help {
    Write-Host "Available commands:" -ForegroundColor Green
    Write-Host "  install     - Install project dependencies"
    Write-Host "  install-dev - Install project + development dependencies"  
    Write-Host "  sync        - Run incremental sync"
    Write-Host "  initial     - Run initial bulk sync"
    Write-Host "  setup       - Setup PostgreSQL schema"
    Write-Host "  health      - Check system health"
    Write-Host "  status      - Show sync status"
    Write-Host "  test        - Run tests"
    Write-Host "  lint        - Run linting checks"
    Write-Host "  format      - Format code with black"
    Write-Host "  clean       - Clean cache and temporary files"
    Write-Host ""
    Write-Host "Examples:" -ForegroundColor Yellow
    Write-Host "  .\dev.ps1 install-dev"
    Write-Host "  .\dev.ps1 setup"
    Write-Host "  .\dev.ps1 sync"
}

function Install-Dependencies {
    Write-Host "Installing project dependencies..." -ForegroundColor Blue
    uv sync
}

function Install-DevDependencies {
    Write-Host "Installing project + development dependencies..." -ForegroundColor Blue
    uv sync --extra dev
}

function Setup-Schema {
    Write-Host "Setting up PostgreSQL schema..." -ForegroundColor Blue
    Write-Host "Make sure you have your CSV files ready:" -ForegroundColor Yellow
    Write-Host "  - tables.csv (from Snowflake INFORMATION_SCHEMA.TABLES)"
    Write-Host "  - columns.csv (from Snowflake INFORMATION_SCHEMA.COLUMNS)"
    Write-Host "  - primary-keys.csv (from Snowflake constraints query)"
    
    $continue = Read-Host "Press Enter to continue or Ctrl+C to cancel"
    
    uv run python scripts/sync_cli.py setup-schema `
        --tables-csv "tables.csv" `
        --columns-csv "columns.csv" `
        --primary-keys-csv "primary-keys.csv"
}

function Run-InitialSync {
    Write-Host "Running initial bulk data sync..." -ForegroundColor Blue
    uv run python scripts/sync_cli.py initial-sync `
        --tables-csv "tables.csv" `
        --columns-csv "columns.csv" `
        --primary-keys-csv "primary-keys.csv"
}

function Run-IncrementalSync {
    Write-Host "Running incremental sync..." -ForegroundColor Blue
    uv run python scripts/sync_cli.py incremental-sync `
        --tables-csv "tables.csv" `
        --columns-csv "columns.csv" `
        --primary-keys-csv "primary-keys.csv"
}

function Check-Health {
    Write-Host "Checking system health..." -ForegroundColor Blue
    uv run python scripts/sync_cli.py health-check
}

function Show-Status {
    Write-Host "Showing sync status..." -ForegroundColor Blue
    uv run python scripts/sync_cli.py status `
        --tables-csv "tables.csv" `
        --columns-csv "columns.csv" `
        --primary-keys-csv "primary-keys.csv"
}

function Run-Tests {
    Write-Host "Running tests..." -ForegroundColor Blue
    uv run pytest
}

function Run-Lint {
    Write-Host "Running linting checks..." -ForegroundColor Blue
    uv run flake8 src/ scripts/
    uv run mypy src/
}

function Format-Code {
    Write-Host "Formatting code with black..." -ForegroundColor Blue
    uv run black src/ scripts/
}

function Clean-Project {
    Write-Host "Cleaning cache and temporary files..." -ForegroundColor Blue
    
    $pathsToRemove = @(
        ".uv-cache",
        "__pycache__",
        ".pytest_cache",
        "build",
        "dist",
        "*.egg-info"
    )
    
    foreach ($path in $pathsToRemove) {
        if (Test-Path $path) {
            Remove-Item -Recurse -Force $path
            Write-Host "Removed $path" -ForegroundColor Gray
        }
    }
    
    # Remove .pyc files
    Get-ChildItem -Recurse -Name "*.pyc" | Remove-Item -Force
    
    # Remove __pycache__ directories
    Get-ChildItem -Recurse -Directory -Name "__pycache__" | Remove-Item -Recurse -Force
    
    Write-Host "Cleanup completed!" -ForegroundColor Green
}

# Main command dispatcher
switch ($Command.ToLower()) {
    "help" { Show-Help }
    "install" { Install-Dependencies }
    "install-dev" { Install-DevDependencies }
    "setup" { Setup-Schema }
    "initial" { Run-InitialSync }
    "sync" { Run-IncrementalSync }
    "health" { Check-Health }
    "status" { Show-Status }
    "test" { Run-Tests }
    "lint" { Run-Lint }
    "format" { Format-Code }
    "clean" { Clean-Project }
    default {
        Write-Host "Unknown command: $Command" -ForegroundColor Red
        Write-Host ""
        Show-Help
    }
}