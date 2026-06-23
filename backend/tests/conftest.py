import os
import pathlib
import sys
import tempfile

# Must be set before any app module is imported (before pytest collection),
# so that database.DB_PATH is computed from this directory and not /app/data.
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="autopatch_test_"))
os.environ["RATELIMIT_DISABLED"] = "1"

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client():
    import main as _main

    with TestClient(_main.app) as client:
        yield client


@pytest.fixture
def anyio_backend():
    return "asyncio"
