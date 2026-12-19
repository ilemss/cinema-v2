from fastapi import FastAPI

from app.core.config import settings
from app.core.error_handlers import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import RequestLoggingMiddleware

setup_logging(settings.debug)

app = FastAPI(title=settings.app_name)
app.add_middleware(RequestLoggingMiddleware)
register_exception_handlers(app)


@app.get("/health")
async def health():
    return {"status": "ok"}
