import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.adapters.file_storage import FileStorageError
from app.api.v1.auth import router as auth_router
from app.api.v1.movies import router as movies_router
from app.api.v1.sessions import router as sessions_router
from app.api.v1.tickets import router as tickets_router
from app.api.v1.users import router as users_router
from app.core.config import settings
from app.core.error_handlers import register_exception_handlers
from app.core.logging import setup_logging
from app.core.middleware import RequestLoggingMiddleware
from app.database import engine
from app.dependencies import get_file_storage

setup_logging(settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    for attempt in range(5):
        try:
            await asyncio.to_thread(get_file_storage().ensure_bucket)
            break
        except FileStorageError as e:
            if attempt == 4:
                logger.warning("S3 bucket init skipped: %s", e)
            else:
                await asyncio.sleep(1)
    yield
    await engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
register_exception_handlers(app)

app.include_router(auth_router, prefix="/v1")
app.include_router(users_router, prefix="/v1")
app.include_router(movies_router, prefix="/v1")
app.include_router(sessions_router, prefix="/v1")
app.include_router(tickets_router, prefix="/v1")


@app.get("/health")
async def health():
    return {"status": "ok"}
