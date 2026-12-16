import os
import sys
import tempfile
from pathlib import Path

# Isolate all file output from the real data/ and artifacts/ folders.
_tmp = tempfile.mkdtemp(prefix="geomarket_test_")
os.environ["GEOMARKET_DATA_DIR"] = _tmp
os.environ["GEOMARKET_MODEL_DIR"] = str(Path(_tmp) / "artifacts")
os.environ["GEOMARKET_BOOT_SOURCE"] = "synthetic"
os.environ["GEOMARKET_USE_TRANSFORMERS"] = "0"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from api.services.market_service import MarketService  # noqa: E402


@pytest.fixture(scope="session")
def service():
    svc = MarketService()
    svc.build("synthetic", save=False)
    return svc
