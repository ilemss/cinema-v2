import asyncio
import logging
from decimal import Decimal

from app.adapters.file_storage import FileStorage, FileStorageError, StoredFileNotFound
from app.adapters.movie_rating import MovieRatingNotFound, MovieRatingProvider, RatingProviderError
from app.core.exceptions import (
    ExternalApiException,
    FileTooLargeException,
    InvalidFileException,
    MovieHasTicketsException,
    MovieNotFoundException,
    PosterNotFoundException,
    RatingNotFoundException,
    StorageUnavailableException,
)
from app.models.movie import Movie
from app.repositories.movie_repository import MovieRepository
from app.schemas.movie import MovieCreateRequest, MovieUpdateRequest

logger = logging.getLogger(__name__)

MAX_POSTER_SIZE_MB = 5
MAX_POSTER_SIZE = MAX_POSTER_SIZE_MB * 1024 * 1024

_IMAGE_SIGNATURES = [
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"GIF87a", "image/gif", "gif"),
    (b"GIF89a", "image/gif", "gif"),
]


def detect_image_type(data: bytes) -> tuple[str, str] | None:
    for signature, content_type, extension in _IMAGE_SIGNATURES:
        if data.startswith(signature):
            return content_type, extension
    return None


class MovieService:
    def __init__(
        self,
        movie_repo: MovieRepository,
        rating_provider: MovieRatingProvider,
        file_storage: FileStorage,
    ) -> None:
        self.movie_repo = movie_repo
        self.rating_provider = rating_provider
        self.file_storage = file_storage

    async def list_movies(
        self,
        page: int,
        size: int,
        search: str | None = None,
        genre: str | None = None,
        year_from: int | None = None,
        year_to: int | None = None,
        min_rating: Decimal | None = None,
    ) -> tuple[list[Movie], int]:
        return await self.movie_repo.list_movies(
            page=page,
            size=size,
            search=search,
            genre=genre,
            year_from=year_from,
            year_to=year_to,
            min_rating=min_rating,
        )

    async def get_movie(self, movie_id: int) -> Movie:
        movie = await self.movie_repo.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundException(movie_id)
        return movie

    async def create_movie(self, data: MovieCreateRequest) -> Movie:
        imdb_id = data.imdb_id
        imdb_rating = None
        if data.fetch_rating:
            rating_info = await self._fetch_rating(
                title=data.title,
                year=data.release_year,
                imdb_id=data.imdb_id,
            )
            imdb_id = rating_info.imdb_id or imdb_id
            imdb_rating = rating_info.imdb_rating
        return await self.movie_repo.create(
            title=data.title,
            description=data.description,
            genre=data.genre,
            release_year=data.release_year,
            duration_minutes=data.duration_minutes,
            imdb_id=imdb_id,
            imdb_rating=imdb_rating,
        )

    async def update_movie(self, movie_id: int, data: MovieUpdateRequest) -> Movie:
        movie = await self.movie_repo.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundException(movie_id)
        reset_rating = (
            data.title != movie.title
            or data.release_year != movie.release_year
            or data.imdb_id != movie.imdb_id
        )
        return await self.movie_repo.update(
            movie=movie,
            title=data.title,
            description=data.description,
            genre=data.genre,
            release_year=data.release_year,
            duration_minutes=data.duration_minutes,
            imdb_id=data.imdb_id,
            reset_rating=reset_rating,
        )

    async def delete_movie(self, movie_id: int) -> None:
        movie = await self.movie_repo.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundException(movie_id)
        if await self.movie_repo.has_active_tickets(movie_id):
            raise MovieHasTicketsException(movie_id)
        poster_key = movie.poster_key
        await self.movie_repo.delete_cancelled_tickets_for_movie(movie_id)
        await self.movie_repo.delete(movie)
        if poster_key:
            try:
                await asyncio.to_thread(self.file_storage.delete, poster_key)
            except FileStorageError:
                logger.warning("Failed to delete poster %s for deleted movie %s", poster_key, movie_id)

    async def sync_rating(self, movie_id: int) -> Movie:
        movie = await self.movie_repo.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundException(movie_id)
        rating_info = await self._fetch_rating(
            title=movie.title,
            year=movie.release_year,
            imdb_id=movie.imdb_id,
        )
        return await self.movie_repo.update_rating(
            movie=movie,
            imdb_id=rating_info.imdb_id,
            imdb_rating=rating_info.imdb_rating,
        )

    async def upload_poster(self, movie_id: int, file_data: bytes, filename: str) -> tuple[str, str]:
        movie = await self.movie_repo.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundException(movie_id)
        if not file_data:
            raise InvalidFileException("Файл пуст")
        if len(file_data) > MAX_POSTER_SIZE:
            raise FileTooLargeException(MAX_POSTER_SIZE_MB)
        detected = detect_image_type(file_data)
        if detected is None:
            raise InvalidFileException("Допустимы только PNG, JPEG и GIF")
        content_type, extension = detected
        key = f"movies/{movie_id}/poster.{extension}"
        old_key = movie.poster_key
        metadata = {"movie-id": str(movie_id), "original-filename": filename}
        try:
            await asyncio.to_thread(self.file_storage.upload, key, file_data, content_type, metadata)
        except FileStorageError:
            logger.exception("Poster upload failed for movie %s", movie_id)
            raise StorageUnavailableException()
        await self.movie_repo.update_poster_key(movie, key)
        if old_key and old_key != key:
            try:
                await asyncio.to_thread(self.file_storage.delete, old_key)
            except FileStorageError:
                logger.warning("Failed to remove old poster %s for movie %s", old_key, movie_id)
        try:
            url = await asyncio.to_thread(self.file_storage.get_download_url, key)
        except FileStorageError:
            logger.exception("Failed to sign poster url for movie %s", movie_id)
            raise StorageUnavailableException()
        return key, url

    async def get_poster_url(self, movie_id: int) -> tuple[str, str]:
        movie = await self.movie_repo.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundException(movie_id)
        if not movie.poster_key:
            raise PosterNotFoundException(movie_id)
        try:
            url = await asyncio.to_thread(self.file_storage.get_download_url, movie.poster_key)
        except StoredFileNotFound:
            raise PosterNotFoundException(movie_id)
        except FileStorageError:
            logger.exception("Failed to get poster url for movie %s", movie_id)
            raise StorageUnavailableException()
        return movie.poster_key, url

    async def delete_poster(self, movie_id: int) -> None:
        movie = await self.movie_repo.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundException(movie_id)
        if not movie.poster_key:
            raise PosterNotFoundException(movie_id)
        poster_key = movie.poster_key
        await self.movie_repo.update_poster_key(movie, None)
        try:
            await asyncio.to_thread(self.file_storage.delete, poster_key)
        except FileStorageError:
            logger.warning("Failed to delete poster %s from storage for movie %s", poster_key, movie_id)

    async def _fetch_rating(self, title: str, year: int | None, imdb_id: str | None):
        try:
            return await self.rating_provider.get_rating(title=title, year=year, imdb_id=imdb_id)
        except MovieRatingNotFound:
            raise RatingNotFoundException(title)
        except RatingProviderError as e:
            raise ExternalApiException(str(e))
