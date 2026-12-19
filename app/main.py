from fastapi import FastAPI

from app.core.config import settings
from app.core.error_handlers import register_exception_handlers

app = FastAPI(title=settings.app_name)
register_exception_handlers(app)


@app.get("/health")
async def health():
    return {"status": "ok"}
