# Makefile for fin-trade-extract-sync project using uv

.PHONY: help install install-dev sync test lint format clean setup health status

# Default target
help:
	@echo "Available commands:"
	@echo "  install     - Install project dependencies"
	@echo "  install-dev - Install project + development dependencies"
	@echo "  sync        - Run incremental sync"
	@echo "  initial     - Run initial bulk sync"
	@echo "  setup       - Setup PostgreSQL schema"
	@echo "  health      - Check system health"
	@echo "  status      - Show sync status"
	@echo "  test        - Run tests"
	@echo "  lint        - Run linting checks"
	@echo "  format      - Format code with black"
	@echo "  clean       - Clean cache and temporary files"

# Installation
install:
	uv sync

install-dev:
	uv sync --extra dev

# Main sync commands (requires CSV files)
setup:
	@echo "Setting up PostgreSQL schema..."
	@echo "Make sure you have your CSV files ready:"
	@echo "  - tables.csv (from Snowflake INFORMATION_SCHEMA.TABLES)"  
	@echo "  - columns.csv (from Snowflake INFORMATION_SCHEMA.COLUMNS)"
	@echo "  - primary-keys.csv (from Snowflake constraints query)"
	@read -p "Press Enter to continue or Ctrl+C to cancel..."
	uv run python scripts/sync_cli.py setup-schema \
		--tables-csv "tables.csv" \
		--columns-csv "columns.csv" \
		--primary-keys-csv "primary-keys.csv"

initial:
	@echo "Running initial bulk data sync..."
	uv run python scripts/sync_cli.py initial-sync \
		--tables-csv "tables.csv" \
		--columns-csv "columns.csv" \
		--primary-keys-csv "primary-keys.csv"

sync:
	@echo "Running incremental sync..."
	uv run python scripts/sync_cli.py incremental-sync \
		--tables-csv "tables.csv" \
		--columns-csv "columns.csv" \
		--primary-keys-csv "primary-keys.csv"

# Monitoring
health:
	uv run python scripts/sync_cli.py health-check

status:
	uv run python scripts/sync_cli.py status \
		--tables-csv "tables.csv" \
		--columns-csv "columns.csv" \
		--primary-keys-csv "primary-keys.csv"

# Development
test:
	uv run pytest

lint:
	uv run flake8 src/ scripts/
	uv run mypy src/

format:
	uv run black src/ scripts/

# Cleanup
clean:
	rm -rf .uv-cache/
	rm -rf __pycache__/
	rm -rf .pytest_cache/
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete