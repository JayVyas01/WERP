from fastapi import FastAPI

from ai_service.classify import router as classify_router
from ai_service.extraction import router as extraction_router
from ai_service.query import router as query_router

app = FastAPI(title="WERP AI Service", version="0.1.0")
app.include_router(extraction_router)
app.include_router(classify_router)
app.include_router(query_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "ai"}
