from decimal import Decimal

from sqlalchemy import delete as sa_delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.movie import Movie
from app.models.session import Session
from app.models.ticket import Ticket


class MovieRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, movie_id: int) -> Movie | None:
        return await self.db.get(Movie, movie_id)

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
        stmt = select(Movie)
        count_stmt = select(func.count()).select_from(Movie)

        conditions = []
        if search:
            conditions.append(Movie.title.ilike(f"%{search.strip()}%"))
        if genre:
            conditions.append(Movie.genre.ilike(f"%{genre.strip()}%"))
        if year_from is not None:
            conditions.append(Movie.release_year >= year_from)
        if year_to is not None:
            conditions.append(Movie.release_year <= year_to)
        if min_rating is not None:
            conditions.append(Movie.imdb_rating >= min_rating)

        for condition in conditions:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)

        total = (await self.db.execute(count_stmt)).scalar_one()
        offset = (page - 1) * size
        result = await self.db.execute(stmt.order_by(Movie.id).offset(offset).limit(size))
        return list(result.scalars().all()), total

    async def create(
        self,
        title: str,
        description: str | None,
        genre: str,
        release_year: int,
        duration_minutes: int,
        imdb_id: str | None = None,
        imdb_rating: Decimal | None = None,
    ) -> Movie:
        movie = Movie(
            title=title,
            description=description,
            genre=genre,
            release_year=release_year,
            duration_minutes=duration_minutes,
            imdb_id=imdb_id,
            imdb_rating=imdb_rating,
        )
        self.db.add(movie)
        await self.db.commit()
        await self.db.refresh(movie)
        return movie

    async def update(
        self,
        movie: Movie,
        title: str,
        description: str | None,
        genre: str,
        release_year: int,
        duration_minutes: int,
        imdb_id: str | None = None,
        reset_rating: bool = False,
    ) -> Movie:
        movie.title = title
        movie.description = description
        movie.genre = genre
        movie.release_year = release_year
        movie.duration_minutes = duration_minutes
        movie.imdb_id = imdb_id
        if reset_rating:
            movie.imdb_rating = None
        await self.db.commit()
        await self.db.refresh(movie)
        return movie

    async def update_rating(
        self,
        movie: Movie,
        imdb_id: str | None,
        imdb_rating: Decimal | None,
    ) -> Movie:
        if imdb_id is not None:
            movie.imdb_id = imdb_id
        movie.imdb_rating = imdb_rating
        await self.db.commit()
        await self.db.refresh(movie)
        return movie

    async def update_poster_key(self, movie: Movie, poster_key: str | None) -> Movie:
        movie.poster_key = poster_key
        await self.db.commit()
        await self.db.refresh(movie)
        return movie

    async def has_active_tickets(self, movie_id: int) -> bool:
        result = await self.db.execute(
            select(Ticket.id)
            .join(Session, Ticket.session_id == Session.id)
            .where(Session.movie_id == movie_id, Ticket.status != "cancelled")
            .limit(1)
        )
        return result.scalar_one_or_none() is not None

    async def delete_cancelled_tickets_for_movie(self, movie_id: int) -> None:
        session_ids = select(Session.id).where(Session.movie_id == movie_id)
        await self.db.execute(
            sa_delete(Ticket).where(
                Ticket.session_id.in_(session_ids),
                Ticket.status == "cancelled",
            )
        )

    async def delete(self, movie: Movie) -> None:
        await self.db.delete(movie)
        await self.db.commit()
