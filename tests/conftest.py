from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app

TEST_API_KEY = "test-key-not-a-secret"


@pytest.fixture()
def app(tmp_path: Path) -> Iterator[Flask]:
    yield create_app({"DATABASE": str(tmp_path / "test.db"), "API_KEY": TEST_API_KEY, "TESTING": True})


@pytest.fixture()
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture()
def auth() -> dict[str, str]:
    return {"X-API-Key": TEST_API_KEY}
