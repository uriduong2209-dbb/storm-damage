"""Tune random forest, export event-level predictions and explain a shallow CART."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from storm_models import run  # noqa: E402

if __name__ == "__main__":
    run("random_forest")
