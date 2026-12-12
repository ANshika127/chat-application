
from pathlib import Path
import os
import sys

import pytest
from dotenv import dotenv_values


BACKEND_DIR = Path(__file__).resolve().parents[1]

env_values = dotenv_values(BACKEND_DIR / ".env")

for key in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD"):
    if env_values.get(key) is not None:
        os.environ.setdefault(key, env_values[key])

os.environ["DB_NAME"] = "chat_application_test"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-for-pytest-2026"

sys.path.insert(0, str(BACKEND_DIR))

from app import app, db


if app.config["SQLALCHEMY_DATABASE_URI"].database != "chat_application_test":
    raise RuntimeError("Tests must use chat_application_test!")


@pytest.fixture(scope="session")
def application():
    app.config.update(TESTING=True)

    yield app

    with app.app_context():
        db.session.remove()


@pytest.fixture()
def client(application):
    return application.test_client()


@pytest.fixture(autouse=True)
def clean_database(application):
    with application.app_context():
        db.drop_all()
        db.create_all()

        yield

        db.session.remove()
        db.drop_all()
