from decimal import Decimal

from app.adapters.movie_rating import MovieRatingNotFound, MovieRatingProvider, RatingProviderError
from app.core.exceptions import (
    ExternalApiException,
    MovieNotFoundException,
    RatingNotFoundException,
)
from app.models.movie import Movie
from app.repositories.movie_repository import MovieRepository
from app.schemas.movie import MovieCreateRequest, MovieUpdateRequest


class MovieService:
    def __init__(
        self,
        movie_repo: MovieRepository,
        rating_provider: MovieRatingProvider,
    ) -> None:
        self.movie_repo = movie_repo
        self.rating_provider = rating_provider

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
        return await self.movie_repo.update(
            movie=movie,
            title=data.title,
            description=data.description,
            genre=data.genre,
            release_year=data.release_year,
            duration_minutes=data.duration_minutes,
            imdb_id=data.imdb_id,
        )

    async def delete_movie(self, movie_id: int) -> None:
        movie = await self.movie_repo.get_by_id(movie_id)
        if movie is None:
            raise MovieNotFoundException(movie_id)
        await self.movie_repo.delete(movie)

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

    async def _fetch_rating(self, title: str, year: int | None, imdb_id: str | None):
        try:
            return await self.rating_provider.get_rating(title=title, year=year, imdb_id=imdb_id)
        except MovieRatingNotFound:
            raise RatingNotFoundException(title)
        except RatingProviderError as e:
            raise ExternalApiException(str(e))
