from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ticket import Ticket


class TicketRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, ticket_id: int) -> Ticket | None:
        return await self.db.get(Ticket, ticket_id)

    async def get_by_id_for_update(self, ticket_id: int) -> Ticket | None:
        result = await self.db.execute(
            select(Ticket)
            .where(Ticket.id == ticket_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def get_active_by_session_and_seat(
        self,
        session_id: int,
        seat_number: int,
        exclude_ticket_id: int | None = None,
    ) -> Ticket | None:
        stmt = select(Ticket).where(
            Ticket.session_id == session_id,
            Ticket.seat_number == seat_number,
            Ticket.status != "cancelled",
        )
        if exclude_ticket_id is not None:
            stmt = stmt.where(Ticket.id != exclude_ticket_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_tickets(
        self,
        page: int,
        size: int,
        session_id: int | None = None,
        user_id: int | None = None,
        status: str | None = None,
        discount_type: str | None = None,
    ) -> tuple[list[Ticket], int]:
        stmt = select(Ticket)
        count_stmt = select(func.count()).select_from(Ticket)

        conditions = []
        if session_id is not None:
            conditions.append(Ticket.session_id == session_id)
        if user_id is not None:
            conditions.append(Ticket.user_id == user_id)
        if status is not None:
            conditions.append(Ticket.status == status)
        if discount_type is not None:
            conditions.append(Ticket.discount_type == discount_type)

        for condition in conditions:
            stmt = stmt.where(condition)
            count_stmt = count_stmt.where(condition)

        total = (await self.db.execute(count_stmt)).scalar_one()
        offset = (page - 1) * size
        result = await self.db.execute(stmt.order_by(Ticket.id).offset(offset).limit(size))
        return list(result.scalars().all()), total

    async def create(
        self,
        session_id: int,
        user_id: int,
        seat_number: int,
        discount_type: str,
        final_price: Decimal,
        status: str,
    ) -> Ticket:
        ticket = Ticket(
            session_id=session_id,
            user_id=user_id,
            seat_number=seat_number,
            discount_type=discount_type,
            final_price=final_price,
            status=status,
        )
        self.db.add(ticket)
        await self.db.commit()
        await self.db.refresh(ticket)
        return ticket

    async def update(
        self,
        ticket: Ticket,
        seat_number: int,
        discount_type: str,
        final_price: Decimal,
        status: str,
    ) -> Ticket:
        ticket.seat_number = seat_number
        ticket.discount_type = discount_type
        ticket.final_price = final_price
        ticket.status = status
        await self.db.commit()
        await self.db.refresh(ticket)
        return ticket

    async def delete(self, ticket: Ticket) -> None:
        await self.db.delete(ticket)
        await self.db.commit()
