from functools import lru_cache

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.movie_rating import MovieRatingProvider
from app.adapters.omdb_adapter import OmdbRatingAdapter
from app.core.config import settings
from app.database import get_db
from app.models.user import User
from app.repositories.movie_repository import MovieRepository
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.services.movie_service import MovieService
from app.services.user_service import UserService

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/v1/auth/login")


def get_user_repository(db: AsyncSession = Depends(get_db)) -> UserRepository:
    return UserRepository(db)


def get_refresh_token_repository(db: AsyncSession = Depends(get_db)) -> RefreshTokenRepository:
    return RefreshTokenRepository(db)


def get_movie_repository(db: AsyncSession = Depends(get_db)) -> MovieRepository:
    return MovieRepository(db)


@lru_cache
def get_rating_provider() -> MovieRatingProvider:
    return OmdbRatingAdapter(
        api_key=settings.omdb_api_key,
        base_url=settings.omdb_base_url,
        timeout=settings.omdb_timeout_seconds,
    )


def get_auth_service(
    user_repo: UserRepository = Depends(get_user_repository),
    refresh_token_repo: RefreshTokenRepository = Depends(get_refresh_token_repository),
) -> AuthService:
    return AuthService(user_repo, refresh_token_repo)


def get_user_service(user_repo: UserRepository = Depends(get_user_repository)) -> UserService:
    return UserService(user_repo)


def get_movie_service(
    movie_repo: MovieRepository = Depends(get_movie_repository),
    rating_provider: MovieRatingProvider = Depends(get_rating_provider),
) -> MovieService:
    return MovieService(movie_repo, rating_provider)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    auth_service: AuthService = Depends(get_auth_service),
) -> User:
    return await auth_service.get_user_from_access_token(token)
