# ========================================================================
# Phụ trách : TV1 – Phạm Hằng (Nền tảng và bảo mật)
# File      : server/app/api/routes/health.py
# Các phần  :
#     health_check()  [GET /health]
# ========================================================================
from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
