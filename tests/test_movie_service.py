from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, create_autospec

import pytest

from app.adapters.file_storage import FileStorage, FileStorageError
from app.adapters.movie_rating import MovieRatingNotFound, MovieRatingProvider, RatingInfo, RatingProviderError
from app.core.exceptions import (
    ExternalApiException,
    FileTooLargeException,
    InvalidFileException,
    MovieHasTicketsException,
    PosterNotFoundException,
    RatingNotFoundException,
    StorageUnavailableException,
)
from app.schemas.movie import MovieCreateRequest, MovieUpdateRequest
from app.services.movie_service import MAX_POSTER_SIZE, MovieService

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG_BYTES = b"\xff\xd8\xff\xe0" + b"\x00" * 64


async def test_create_movie_with_rating_fetches_from_adapter():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    rating_provider.get_rating.return_value = RatingInfo(imdb_id="tt1375666", imdb_rating=Decimal("8.8"))
    repo.create.return_value = SimpleNamespace(id=1, title="Inception", imdb_rating=Decimal("8.8"))

    service = MovieService(repo, rating_provider, storage)
    movie = await service.create_movie(
        MovieCreateRequest(
            title="Inception",
            genre="Sci-Fi",
            release_year=2010,
            duration_minutes=148,
            fetch_rating=True,
        )
    )

    assert movie.imdb_rating == Decimal("8.8")
    rating_provider.get_rating.assert_awaited_once_with(title="Inception", year=2010, imdb_id=None)
    repo.create.assert_awaited_once()


async def test_sync_rating_not_found_raises():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    repo.get_by_id.return_value = SimpleNamespace(id=1, title="Unknown", release_year=2020, imdb_id=None)
    rating_provider.get_rating.side_effect = MovieRatingNotFound("Unknown")

    service = MovieService(repo, rating_provider, storage)
    with pytest.raises(RatingNotFoundException):
        await service.sync_rating(1)


async def test_sync_rating_provider_error_raises_external_api_exception():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    repo.get_by_id.return_value = SimpleNamespace(id=1, title="Inception", release_year=2010, imdb_id=None)
    rating_provider.get_rating.side_effect = RatingProviderError("timeout")

    service = MovieService(repo, rating_provider, storage)
    with pytest.raises(ExternalApiException):
        await service.sync_rating(1)


async def test_upload_poster_valid_png_saves_key_and_returns_url():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    movie = SimpleNamespace(id=1, poster_key=None)
    repo.get_by_id.return_value = movie
    storage.upload.return_value = "movies/1/poster.png"
    storage.get_download_url.return_value = "http://localhost:9000/movie-posters/movies/1/poster.png?sig=1"

    service = MovieService(repo, rating_provider, storage)
    key, url = await service.upload_poster(1, PNG_BYTES, "poster.png")

    assert key == "movies/1/poster.png"
    assert url.startswith("http://localhost:9000/")
    storage.upload.assert_called_once_with(
        "movies/1/poster.png",
        PNG_BYTES,
        "image/png",
        {"movie-id": "1", "original-filename": "poster.png"},
    )
    repo.update_poster_key.assert_awaited_once_with(movie, "movies/1/poster.png")


async def test_upload_poster_rejects_fake_image():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    repo.get_by_id.return_value = SimpleNamespace(id=1, poster_key=None)

    service = MovieService(repo, rating_provider, storage)
    with pytest.raises(InvalidFileException):
        await service.upload_poster(1, b"plain text pretending to be png", "fake.png")

    storage.upload.assert_not_called()


async def test_upload_poster_rejects_oversized_file():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    repo.get_by_id.return_value = SimpleNamespace(id=1, poster_key=None)

    service = MovieService(repo, rating_provider, storage)
    with pytest.raises(FileTooLargeException):
        await service.upload_poster(1, PNG_BYTES + b"\x00" * MAX_POSTER_SIZE, "huge.png")

    storage.upload.assert_not_called()


async def test_upload_poster_replaces_old_key_and_deletes_previous():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    movie = SimpleNamespace(id=1, poster_key="movies/1/poster.png")
    repo.get_by_id.return_value = movie
    storage.get_download_url.return_value = "http://localhost:9000/signed"

    service = MovieService(repo, rating_provider, storage)
    key, _ = await service.upload_poster(1, JPEG_BYTES, "new.jpg")

    assert key == "movies/1/poster.jpg"
    storage.delete.assert_called_once_with("movies/1/poster.png")


async def test_delete_poster_removes_object_and_clears_key():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    movie = SimpleNamespace(id=1, poster_key="movies/1/poster.png")
    repo.get_by_id.return_value = movie

    service = MovieService(repo, rating_provider, storage)
    await service.delete_poster(1)

    storage.delete.assert_called_once_with("movies/1/poster.png")
    repo.update_poster_key.assert_awaited_once_with(movie, None)


async def test_get_poster_missing_raises():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    repo.get_by_id.return_value = SimpleNamespace(id=1, poster_key=None)

    service = MovieService(repo, rating_provider, storage)
    with pytest.raises(PosterNotFoundException):
        await service.get_poster_url(1)


async def test_get_poster_storage_down_raises_502():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    repo.get_by_id.return_value = SimpleNamespace(id=1, poster_key="movies/1/poster.png")
    storage.get_download_url.side_effect = FileStorageError("connection refused")

    service = MovieService(repo, rating_provider, storage)
    with pytest.raises(StorageUnavailableException):
        await service.get_poster_url(1)


async def test_delete_movie_with_active_tickets_raises():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    repo.get_by_id.return_value = SimpleNamespace(id=1, poster_key=None)
    repo.has_active_tickets.return_value = True

    service = MovieService(repo, rating_provider, storage)
    with pytest.raises(MovieHasTicketsException):
        await service.delete_movie(1)

    repo.delete.assert_not_awaited()


async def test_delete_movie_cleans_cancelled_tickets_first():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    movie = SimpleNamespace(id=1, poster_key=None)
    repo.get_by_id.return_value = movie
    repo.has_active_tickets.return_value = False

    service = MovieService(repo, rating_provider, storage)
    await service.delete_movie(1)

    repo.delete_cancelled_tickets_for_movie.assert_awaited_once_with(1)
    repo.delete.assert_awaited_once_with(movie)


async def test_update_movie_title_change_resets_rating():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    movie = SimpleNamespace(
        id=1,
        title="Inception",
        description=None,
        genre="Sci-Fi",
        release_year=2010,
        duration_minutes=148,
        imdb_id="tt1375666",
        imdb_rating=Decimal("8.8"),
    )
    repo.get_by_id.return_value = movie

    service = MovieService(repo, rating_provider, storage)
    await service.update_movie(
        1,
        MovieUpdateRequest(
            title="Interstellar",
            description="Space",
            genre="Sci-Fi",
            release_year=2014,
            duration_minutes=169,
            imdb_id=None,
        ),
    )

    assert repo.update.call_args.kwargs["reset_rating"] is True


async def test_delete_poster_clears_db_even_if_storage_delete_fails():
    repo = AsyncMock()
    rating_provider = create_autospec(MovieRatingProvider, instance=True)
    storage = create_autospec(FileStorage, instance=True)
    movie = SimpleNamespace(id=1, poster_key="movies/1/poster.png")
    repo.get_by_id.return_value = movie
    storage.delete.side_effect = FileStorageError("s3 temporary error")

    service = MovieService(repo, rating_provider, storage)
    await service.delete_poster(1)

    repo.update_poster_key.assert_awaited_once_with(movie, None)
