import sqlalchemy
from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import AsyncSession

from backend.db.connection import get_db_session

app = FastAPI(title="WERP Backend", version="0.1.0")


@app.get("/health")
async def health(
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    try:
        await db.execute(sqlalchemy.text("SELECT 1"))
        db_status = "ok"
    except Exception:
        db_status = "error"
    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "service": "backend",
        "checks": {"database": db_status},
    }
