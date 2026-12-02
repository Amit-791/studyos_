"""Test setup: a throwaway database and a test-only secret, set before the app is imported."""
import os
import sys
import tempfile
from pathlib import Path

_tmp_dir = tempfile.mkdtemp()
os.environ["TESTING"] = "1"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256-0123456789"
# Set TEST_DATABASE_URL to run the whole suite on PostgreSQL instead of a temporary SQLite file.
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{_tmp_dir}/test.db"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from database import Base, engine  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture()
def client():
    import mailer
    import ratelimit

    ratelimit.reset()
    mailer.outbox.clear()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
