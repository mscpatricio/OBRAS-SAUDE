import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_tmp = Path(tempfile.mkdtemp()) / "teste_demo.sqlite"
os.environ["DATABASE_PATH"] = str(_tmp)
os.environ["MODO_DEMO"] = "true"


@pytest.fixture(autouse=True)
def banco_novo():
    from sintetico.gerar import gerar
    gerar(_tmp)
    yield


@pytest.fixture
def cliente():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@pytest.fixture
def entrar(cliente):
    def _f(login):
        r = cliente.post("/api/auth/entrar", json={"login": login, "senha": "demo"})
        assert r.status_code == 200, r.text
        return {"Authorization": "Bearer " + r.json()["token"]}
    return _f
