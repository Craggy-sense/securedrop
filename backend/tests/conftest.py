import os
import pytest


os.environ.setdefault("SECUREDROP_DATABASE_URL", "sqlite+pysqlite:///:memory:")

from app.db import Base, engine


@pytest.fixture(autouse=True)
def reset_database():
    """Keep tests independent while using a fast in-memory database."""

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
