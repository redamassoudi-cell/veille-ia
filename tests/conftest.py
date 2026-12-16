import os

os.environ.setdefault("DATABASE_URL", "postgresql://veille:veille@localhost:5432/veille_test")
os.environ["SCHEDULER_ENABLED"] = "false"
os.environ["ADMIN_PASSWORD"] = "motdepasse-de-test"
os.environ["SECRET_KEY"] = "cle-de-test"
os.environ["ANTHROPIC_API_KEY"] = "sk-test"
os.environ["FETCH_FULL_TEXT"] = "false"

import pytest
from sqlalchemy import text

from app.db import Base, engine, init_db


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    init_db()
    yield
