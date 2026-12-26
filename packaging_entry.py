"""PyInstaller entry point — imports absolutely, then delegates to package CLI."""
import sys
from receipt_chain.cli import main
sys.exit(main())
