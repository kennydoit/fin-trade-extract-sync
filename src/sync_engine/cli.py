"""CLI entry point for the sync engine."""

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

def main():
    """Main entry point for the CLI."""
    # Import here to avoid path issues
    from scripts.sync_cli import cli
    cli()

if __name__ == "__main__":
    main()