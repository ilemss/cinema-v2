from functools import lru_cache

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.file_storage import FileStorage
from app.adapters.movie_rating import MovieRatingProvider
from app.adapters.omdb_adapter import OmdbRatingAdapter
from app.adapters.s3_client import create_s3_client
from app.adapters.s3_storage import S3Storage
from app.core.config import settings
from app.database import get_db
from app.models.user import User
from app.repositories.movie_repository import MovieRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.ticket_repository import TicketRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.movie_service import MovieService
from app.services.session_service import SessionService
from app.services.ticket_service import TicketService
from app.services.user_service import UserService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/v1/auth/login")


def get_user_repository(db: AsyncSession = Depends(get_db)) -> UserRepository:
    return UserRepository(db)


def get_refresh_token_repository(db: AsyncSession = Depends(get_db)) -> RefreshTokenRepository:
    return RefreshTokenRepository(db)


def get_movie_repository(db: AsyncSession = Depends(get_db)) -> MovieRepository:
    return MovieRepository(db)


def get_session_repository(db: AsyncSession = Depends(get_db)) -> SessionRepository:
    return SessionRepository(db)


def get_ticket_repository(db: AsyncSession = Depends(get_db)) -> TicketRepository:
    return TicketRepository(db)


@lru_cache
def get_rating_provider() -> MovieRatingProvider:
    return OmdbRatingAdapter(
        api_key=settings.omdb_api_key,
        base_url=settings.omdb_base_url,
        timeout=settings.omdb_timeout_seconds,
    )


@lru_cache
def get_file_storage() -> FileStorage:
    client = create_s3_client()
    public_client = None
    if settings.s3_public_endpoint and settings.s3_public_endpoint != settings.s3_endpoint:
        public_client = create_s3_client(settings.s3_public_endpoint)
    return S3Storage(client=client, bucket=settings.s3_bucket, public_client=public_client)


def get_auth_service(
    user_repo: UserRepository = Depends(get_user_repository),
    refresh_token_repo: RefreshTokenRepository = Depends(get_refresh_token_repository),
) -> AuthService:
    return AuthService(user_repo, refresh_token_repo)


def get_user_service(
    user_repo: UserRepository = Depends(get_user_repository),
    refresh_token_repo: RefreshTokenRepository = Depends(get_refresh_token_repository),
) -> UserService:
    return UserService(user_repo, refresh_token_repo)


def get_movie_service(
    movie_repo: MovieRepository = Depends(get_movie_repository),
    rating_provider: MovieRatingProvider = Depends(get_rating_provider),
    file_storage: FileStorage = Depends(get_file_storage),
) -> MovieService:
    return MovieService(movie_repo, rating_provider, file_storage)


def get_session_service(
    session_repo: SessionRepository = Depends(get_session_repository),
    movie_repo: MovieRepository = Depends(get_movie_repository),
) -> SessionService:
    return SessionService(session_repo, movie_repo)


def get_ticket_service(
    ticket_repo: TicketRepository = Depends(get_ticket_repository),
    session_repo: SessionRepository = Depends(get_session_repository),
) -> TicketService:
    return TicketService(ticket_repo, session_repo)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    return await auth_service.get_user_from_access_token(token)
