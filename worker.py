"""Background entry point. It never prints the environment or API tokens."""

import os
import sys

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"

from core.config import prepare_folders
from core.pipeline import safe_run
from core.storage import initialize

if __name__ == "__main__":
    prepare_folders()
    initialize()
    result = safe_run(sys.argv[1])
    sys.exit(0 if result else 1)
