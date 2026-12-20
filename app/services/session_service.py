from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from app.core.exceptions import (
    InvalidSeatException,
    MovieNotFoundException,
    SessionHasTicketsException,
    SessionInPastException,
    SessionNotFoundException,
    SessionTimeConflictException,
)
from app.models.session import Session
from app.repositories.movie_repository import MovieRepository
from app.repositories.session_repository import SessionRepository
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class SessionService:
    def __init__(
        self,
        session_repo: SessionRepository,
        movie_repo: MovieRepository,
    ) -> None:
        self.session_repo = session_repo
        self.movie_repo = movie_repo

    async def list_sessions(
        self,
        page: int,
        size: int,
        movie_id: int | None = None,
        hall_number: int | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        max_price: Decimal | None = None,
    ) -> tuple[list[Session], int]:
        return await self.session_repo.list_sessions(
            page=page,
            size=size,
            movie_id=movie_id,
            hall_number=hall_number,
            date_from=_ensure_utc(date_from) if date_from else None,
            date_to=_ensure_utc(date_to) if date_to else None,
            max_price=max_price,
        )

    async def get_session(self, session_id: int) -> Session:
        session = await self.session_repo.get_by_id(session_id)
        if session is None:
            raise SessionNotFoundException(session_id)
        return session

    async def get_seats(self, session_id: int) -> dict[str, Any]:
        session = await self.session_repo.get_by_id(session_id)
        if session is None:
            raise SessionNotFoundException(session_id)
        occupied = await self.session_repo.get_occupied_seats(session_id)
        occupied_set = set(occupied)
        available = [seat for seat in range(1, session.total_seats + 1) if seat not in occupied_set]
        return {
            "session_id": session.id,
            "total_seats": session.total_seats,
            "occupied_seats": occupied,
            "available_seats": available,
        }

    async def create_session(self, data: SessionCreateRequest) -> Session:
        movie = await self.movie_repo.get_by_id(data.movie_id)
        if movie is None:
            raise MovieNotFoundException(data.movie_id)
        start_time = _ensure_utc(data.start_time)
        if start_time <= datetime.now(timezone.utc):
            raise SessionInPastException()
        await self._check_hall_conflict(
            hall_number=data.hall_number,
            start_time=start_time,
            duration_minutes=movie.duration_minutes,
        )
        return await self.session_repo.create(
            movie_id=data.movie_id,
            hall_number=data.hall_number,
            start_time=start_time,
            base_price=data.base_price,
            total_seats=data.total_seats,
        )

    async def update_session(self, session_id: int, data: SessionUpdateRequest) -> Session:
        session = await self.session_repo.get_by_id_for_update(session_id)
        if session is None:
            raise SessionNotFoundException(session_id)
        if _ensure_utc(session.start_time) <= datetime.now(timezone.utc):
            raise SessionInPastException(session_id)
        movie = await self.movie_repo.get_by_id(data.movie_id)
        if movie is None:
            raise MovieNotFoundException(data.movie_id)
        start_time = _ensure_utc(data.start_time)
        if start_time <= datetime.now(timezone.utc):
            raise SessionInPastException(session_id)
        occupied = await self.session_repo.get_occupied_seats(session_id)
        if occupied:
            if (
                data.movie_id != session.movie_id
                or start_time != _ensure_utc(session.start_time)
                or data.base_price != session.base_price
            ):
                raise SessionHasTicketsException(
                    session_id,
                    f"Нельзя менять фильм, время или цену сеанса {session_id}, пока есть активные билеты",
                )
            if max(occupied) > data.total_seats:
                raise InvalidSeatException(max(occupied), data.total_seats)
        await self._check_hall_conflict(
            hall_number=data.hall_number,
            start_time=start_time,
            duration_minutes=movie.duration_minutes,
            exclude_session_id=session_id,
        )
        return await self.session_repo.update(
            session=session,
            movie_id=data.movie_id,
            hall_number=data.hall_number,
            start_time=start_time,
            base_price=data.base_price,
            total_seats=data.total_seats,
        )

    async def delete_session(self, session_id: int) -> None:
        session = await self.session_repo.get_by_id_for_update(session_id)
        if session is None:
            raise SessionNotFoundException(session_id)
        occupied = await self.session_repo.get_occupied_seats(session_id)
        if occupied:
            raise SessionHasTicketsException(session_id)
        await self.session_repo.delete_cancelled_tickets(session_id)
        await self.session_repo.delete(session)

    async def _check_hall_conflict(
        self,
        hall_number: int,
        start_time: datetime,
        duration_minutes: int,
        exclude_session_id: int | None = None,
    ) -> None:
        end_time = start_time + timedelta(minutes=duration_minutes)
        existing = await self.session_repo.list_hall_sessions_with_duration(
            hall_number=hall_number,
            exclude_session_id=exclude_session_id,
        )
        for other_session, other_duration in existing:
            other_start = _ensure_utc(other_session.start_time)
            other_end = other_start + timedelta(minutes=other_duration)
            if start_time < other_end and other_start < end_time:
                raise SessionTimeConflictException(hall_number)
