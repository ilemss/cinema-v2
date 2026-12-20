from fastapi import FastAPI

from app.api.v1.auth import router as auth_router
from app.api.v1.movies import router as movies_router
from app.api.v1.sessions import router as sessions_router
from app.api.v1.tickets import router as tickets_router
from app.api.v1.users import router as users_router
from app.core.config import settings
from app.core.error_handlers import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import RequestLoggingMiddleware

setup_logging(settings.debug)

app = FastAPI(title=settings.app_name)
app.add_middleware(RequestLoggingMiddleware)
register_exception_handlers(app)

app.include_router(auth_router, prefix="/v1")
app.include_router(users_router, prefix="/v1")
app.include_router(movies_router, prefix="/v1")
app.include_router(sessions_router, prefix="/v1")
app.include_router(tickets_router, prefix="/v1")


@app.get("/health")
async def health():
    return {"status": "ok"}
