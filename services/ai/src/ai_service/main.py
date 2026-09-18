from fastapi import FastAPI

from ai_service.extraction import router as extraction_router

app = FastAPI(title="WERP AI Service", version="0.1.0")
app.include_router(extraction_router)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "ai"}
