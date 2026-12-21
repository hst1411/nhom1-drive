# ========================================================================
# Phụ trách : TV1 – Phạm Hằng (Nền tảng và bảo mật)
# File      : server/tests/test_health.py
# Các phần  :
#     test_health_check()
# ========================================================================
from fastapi.testclient import TestClient

from app.main import app


def test_health_check() -> None:
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
