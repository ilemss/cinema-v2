from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from app.core.exceptions import (
    ForbiddenException,
    InvalidSeatException,
    InvalidTicketStatusException,
    SeatAlreadyTakenException,
    SessionInPastException,
    SessionNotFoundException,
    TicketNotFoundException,
)
from app.models.ticket import Ticket
from app.repositories.session_repository import SessionRepository
from app.repositories.ticket_repository import TicketRepository
from app.schemas.ticket import DiscountType, TicketCreateRequest, TicketStatus, TicketUpdateRequest

WEEKEND_MULTIPLIER = Decimal("1.20")

DISCOUNT_MULTIPLIERS = {
    DiscountType.NONE: Decimal("1.00"),
    DiscountType.STUDENT: Decimal("0.80"),
    DiscountType.PENSIONER: Decimal("0.70"),
    DiscountType.CHILD: Decimal("0.50"),
}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class TicketService:
    def __init__(
        self,
        ticket_repo: TicketRepository,
        session_repo: SessionRepository,
    ) -> None:
        self.ticket_repo = ticket_repo
        self.session_repo = session_repo

    def calculate_price(
        self,
        base_price: Decimal,
        start_time: datetime,
        discount_type: DiscountType,
    ) -> Decimal:
        price = Decimal(base_price)
        if _ensure_utc(start_time).weekday() in (5, 6):
            price = price * WEEKEND_MULTIPLIER
        price = price * DISCOUNT_MULTIPLIERS[discount_type]
        return price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    async def list_tickets(
        self,
        page: int,
        size: int,
        session_id: int | None = None,
        user_id: int | None = None,
        status: TicketStatus | None = None,
        discount_type: DiscountType | None = None,
    ) -> tuple[list[Ticket], int]:
        return await self.ticket_repo.list_tickets(
            page=page,
            size=size,
            session_id=session_id,
            user_id=user_id,
            status=status.value if status is not None else None,
            discount_type=discount_type.value if discount_type is not None else None,
        )

    async def get_ticket(self, ticket_id: int, current_user_id: int) -> Ticket:
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if ticket is None:
            raise TicketNotFoundException(ticket_id)
        if ticket.user_id != current_user_id:
            raise ForbiddenException("Нет доступа к чужому билету")
        return ticket

    async def create_ticket(self, data: TicketCreateRequest, user_id: int) -> Ticket:
        session = await self.session_repo.get_by_id_for_update(data.session_id)
        if session is None:
            raise SessionNotFoundException(data.session_id)
        if _ensure_utc(session.start_time) <= datetime.now(timezone.utc):
            raise SessionInPastException(session.id)
        if data.seat_number < 1 or data.seat_number > session.total_seats:
            raise InvalidSeatException(data.seat_number, session.total_seats)
        occupied = await self.ticket_repo.get_active_by_session_and_seat(session.id, data.seat_number)
        if occupied is not None:
            raise SeatAlreadyTakenException(session.id, data.seat_number)
        final_price = self.calculate_price(session.base_price, session.start_time, data.discount_type)
        return await self.ticket_repo.create(
            session_id=session.id,
            user_id=user_id,
            seat_number=data.seat_number,
            discount_type=data.discount_type.value,
            final_price=final_price,
            status=TicketStatus.BOOKED.value,
        )

    async def update_ticket(
        self,
        ticket_id: int,
        data: TicketUpdateRequest,
        current_user_id: int,
    ) -> Ticket:
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if ticket is None:
            raise TicketNotFoundException(ticket_id)
        if ticket.user_id != current_user_id:
            raise ForbiddenException("Можно изменять только свои билеты")
        session = await self.session_repo.get_by_id_for_update(ticket.session_id)
        if session is None:
            raise SessionNotFoundException(ticket.session_id)
        ticket = await self.ticket_repo.get_by_id_for_update(ticket_id)
        if ticket is None:
            raise TicketNotFoundException(ticket_id)
        if _ensure_utc(session.start_time) <= datetime.now(timezone.utc):
            raise SessionInPastException(session.id)
        if ticket.status == TicketStatus.CANCELLED.value:
            raise InvalidTicketStatusException("Отменённый билет нельзя изменить")
        if ticket.status == TicketStatus.PAID.value:
            if data.status == TicketStatus.BOOKED:
                raise InvalidTicketStatusException("Оплаченный билет нельзя вернуть в статус брони")
            if data.seat_number != ticket.seat_number or data.discount_type.value != ticket.discount_type:
                raise InvalidTicketStatusException("Нельзя менять место или льготу у оплаченного билета")
        if data.seat_number < 1 or data.seat_number > session.total_seats:
            raise InvalidSeatException(data.seat_number, session.total_seats)
        if data.status != TicketStatus.CANCELLED:
            occupied = await self.ticket_repo.get_active_by_session_and_seat(
                session.id,
                data.seat_number,
                exclude_ticket_id=ticket.id,
            )
            if occupied is not None:
                raise SeatAlreadyTakenException(session.id, data.seat_number)
        final_price = (
            ticket.final_price
            if ticket.status == TicketStatus.PAID.value
            else self.calculate_price(session.base_price, session.start_time, data.discount_type)
        )
        return await self.ticket_repo.update(
            ticket=ticket,
            seat_number=data.seat_number,
            discount_type=data.discount_type.value,
            final_price=final_price,
            status=data.status.value,
        )

    async def delete_ticket(self, ticket_id: int, current_user_id: int) -> None:
        ticket = await self.ticket_repo.get_by_id(ticket_id)
        if ticket is None:
            raise TicketNotFoundException(ticket_id)
        if ticket.user_id != current_user_id:
            raise ForbiddenException("Можно удалить только свой билет")
        session = await self.session_repo.get_by_id_for_update(ticket.session_id)
        if session is None:
            raise SessionNotFoundException(ticket.session_id)
        ticket = await self.ticket_repo.get_by_id_for_update(ticket_id)
        if ticket is None:
            raise TicketNotFoundException(ticket_id)
        if _ensure_utc(session.start_time) <= datetime.now(timezone.utc):
            raise SessionInPastException(session.id)
        if ticket.status == TicketStatus.PAID.value:
            raise InvalidTicketStatusException("Оплаченный билет нельзя удалить")
        await self.ticket_repo.delete(ticket)
