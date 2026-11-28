import atexit
import os
import shutil
import tempfile
from pathlib import Path
import sys

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND.parent))
_TEST_DATA = Path(tempfile.mkdtemp(prefix="cybershield-tests-"))
os.environ["CYBERSHIELD_DB_PATH"] = str(_TEST_DATA / "test.sqlite3")
atexit.register(shutil.rmtree, _TEST_DATA, ignore_errors=True)

import pytest
from backend import database
from backend import accounts
from backend.app import app
from backend.chatbot import conversations, rate_limiter

@pytest.fixture
def client():
    database.DB_PATH = _TEST_DATA / "test.sqlite3"
    if database.DB_PATH.exists(): database.DB_PATH.unlink()
    database.init_db()
    accounts.init_accounts()
    conversations.clear()
    rate_limiter.clear()
    app.config.update(CHAT_RATE_LIMIT_PER_MINUTE=20, REQUIRE_LOGIN=False)
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client

