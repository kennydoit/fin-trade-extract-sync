# UV Usage Guide for fin-trade-extract-sync

This project is configured to work seamlessly with `uv`, the fast Python package manager.

## 🚀 Quick Start with UV

### 1. Install UV (if not already installed)
```bash
# Windows (PowerShell)
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS/Linux  
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Install Project Dependencies
```bash
# Install all dependencies (creates .venv automatically)
uv sync

# Install with development dependencies
uv sync --extra dev
```

### 3. Activate Environment
```bash
# Activate the virtual environment
source .venv/bin/activate  # Linux/macOS
# or
.venv\Scripts\activate     # Windows
```

## 📦 UV Commands for This Project

### Environment Management
```bash
# Create/sync environment with all dependencies
uv sync

# Install additional package
uv add pandas

# Remove a package  
uv remove pandas

# Update all packages
uv sync --upgrade

# Show installed packages
uv pip list
```

### Running Scripts
```bash
# Run the CLI directly (no activation needed)
uv run python scripts/sync_cli.py --help

# Run with specific CSV files
uv run python scripts/sync_cli.py setup-schema \
    --tables-csv "tables.csv" \
    --columns-csv "columns.csv"

# Run incremental sync
uv run python scripts/sync_cli.py incremental-sync \
    --tables-csv "tables.csv" \
    --columns-csv "columns.csv"

# Check health
uv run python scripts/sync_cli.py health-check
```

### Development Commands  
```bash
# Run tests
uv run pytest

# Format code
uv run black src/ scripts/

# Lint code
uv run flake8 src/
uv run mypy src/

# Install pre-commit hooks
uv run pre-commit install
```

## 🛠️ Convenient Helper Scripts

### PowerShell (Windows)
```powershell
# Install dependencies
```powershell
# Install dependencies
.\dev.ps1 install-dev

# Setup schema
.\dev.ps1 setup

# Run sync
.\dev.ps1 sync

# Check health
.\dev.ps1 health
```

### Make (Linux/macOS/Windows with WSL)
```bash
# Install dependencies
make install-dev

# Setup schema  
make setup

# Run sync
make sync

# Check health
make health
```

## 🔧 UV Configuration

The project includes:
- **pyproject.toml**: Main project configuration with all dependencies
- **uv.toml**: UV-specific settings for workspace and Python version management
- **Optional dependencies**: Organized groups (dev, jupyter, monitoring)

## 💡 Benefits of Using UV

1. **Speed**: Much faster than pip/conda
2. **Reproducibility**: Lock file ensures consistent environments
3. **Workspace Management**: Handles virtual environments automatically
4. **Cross-platform**: Works on Windows, macOS, and Linux
5. **Modern**: Built with modern Python packaging standards

## 📂 Project Structure with UV

```
fin-trade-extract-sync/
├── pyproject.toml         # Main project config (dependencies, metadata)
├── uv.toml               # UV-specific configuration  
├── uv.lock               # Dependency lock file (auto-generated)
├── .venv/                # Virtual environment (auto-created by uv)
├── dev.ps1               # PowerShell helper script
├── Makefile              # Make helper commands
└── src/sync_engine/      # Your Python modules
```

## 🔄 Migration from pip/conda

If you were using pip/conda before:

```bash
# Remove old environments
conda deactivate  # if using conda
rm -rf venv/      # remove old pip venv

# Install with uv
uv sync --dev

# All your existing commands now use 'uv run' prefix
uv run python scripts/sync_cli.py health-check
```

## 🐛 Troubleshooting

### Common Issues:
1. **Python version**: UV will auto-download Python 3.13 if needed
2. **Lock file conflicts**: Delete `uv.lock` and run `uv sync` to regenerate  
3. **Cache issues**: Run `uv cache clean` to clear package cache
4. **Permission errors**: Ensure you have write access to project directory

### Useful UV Commands:
```bash
# Check UV version
uv --version

# Show project info
uv info

# Clear cache
uv cache clean

# Verbose output for debugging
uv sync -v
```