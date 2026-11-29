"""Tune L1 logistic regression and export event-level predictions."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from storm_models import run  # noqa: E402

if __name__ == "__main__":
    run("lasso")
