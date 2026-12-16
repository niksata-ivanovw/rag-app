import sys
from pathlib import Path

# Lets the tests import `app` when pytest runs from backend/ or from the repository root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
