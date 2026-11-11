# services/backend/src/backend/main.py
from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import settings
from backend.db.connection import get_db_session
from backend.webhook.router import router as webhook_router
from backend.webhook.simulate import router as simulate_router

app = FastAPI(title="WERP Backend", version="0.1.0")
app.include_router(webhook_router)
if settings.dev_endpoints_enabled:
    app.include_router(simulate_router)


@app.get("/health")
async def health(db: AsyncSession = Depends(get_db_session)) -> dict:
    try:
        from sqlalchemy import text
        await db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        db_status = "error"
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "service": "backend",
        "checks": {"database": db_status},
    }
