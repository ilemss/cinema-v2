from datetime import datetime
from decimal import Decimal

from sqlalchemy import delete as sa_delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.movie import Movie
from app.models.session import Session
from app.models.ticket import Ticket


class SessionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, session_id: int) -> Session | None:
        return await self.db.get(Session, session_id)

    async def get_by_id_for_update(self, session_id: int) -> Session | None:
        result = await self.db.execute(
            select(Session).where(Session.id == session_id).with_for_update()
        )
        return result.scalar_one_or_none()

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
        stmt = select(Session)
        count_stmt = select(func.count()).select_from(Session)

        conditions = []
        if movie_id is not None:
            conditions.append(Session.movie_id == movie_id)
        if hall_number is not None:
            conditions.append(Session.hall_number == hall_number)
        if date_from is not None:
            conditions.append(Session.start_time >= date_from)
        if date_to is not None:
            conditions.append(Session.start_time <= date_to)
        if max_price is not None:
            conditions.append(Session.base_price <= max_price)

        for condition in conditions:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)

        total = (await self.db.execute(count_stmt)).scalar_one()
        offset = (page - 1) * size
        result = await self.db.execute(
            stmt.order_by(Session.start_time, Session.id).offset(offset).limit(size)
        )
        return list(result.scalars().all()), total

    async def list_hall_sessions_with_duration(
        self,
        hall_number: int,
        exclude_session_id: int | None = None,
    ) -> list[tuple[Session, int]]:
        stmt = (
            select(Session, Movie.duration_minutes)
            .join(Movie, Session.movie_id == Movie.id)
            .where(Session.hall_number == hall_number)
        )
        if exclude_session_id is not None:
            stmt = stmt.where(Session.id != exclude_session_id)
        result = await self.db.execute(stmt)
        return [(row[0], row[1]) for row in result.all()]

    async def get_occupied_seats(self, session_id: int) -> list[int]:
        result = await self.db.execute(
            select(Ticket.seat_number)
            .where(Ticket.session_id == session_id, Ticket.status != "cancelled")
            .order_by(Ticket.seat_number)
        )
        return list(result.scalars().all())

    async def create(
        self,
        movie_id: int,
        hall_number: int,
        start_time: datetime,
        base_price: Decimal,
        total_seats: int,
    ) -> Session:
        session = Session(
            movie_id=movie_id,
            hall_number=hall_number,
            start_time=start_time,
            base_price=base_price,
            total_seats=total_seats,
        )
        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(session)
        return session

    async def update(
        self,
        session: Session,
        movie_id: int,
        hall_number: int,
        start_time: datetime,
        base_price: Decimal,
        total_seats: int,
    ) -> Session:
        session.movie_id = movie_id
        session.hall_number = hall_number
        session.start_time = start_time
        session.base_price = base_price
        session.total_seats = total_seats
        await self.db.commit()
        await self.db.refresh(session)
        return session

    async def delete_cancelled_tickets(self, session_id: int) -> None:
        await self.db.execute(
            sa_delete(Ticket).where(
                Ticket.session_id == session_id,
                Ticket.status == "cancelled",
            )
        )

    async def delete(self, session: Session) -> None:
        await self.db.delete(session)
        await self.db.commit()
