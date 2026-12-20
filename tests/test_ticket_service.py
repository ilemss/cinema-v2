from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import (
    ForbiddenException,
    InvalidSeatException,
    InvalidTicketStatusException,
    SeatAlreadyTakenException,
    SessionInPastException,
)
from app.schemas.ticket import DiscountType, TicketCreateRequest, TicketStatus, TicketUpdateRequest
from app.services.ticket_service import TicketService


def _future_weekday(target_weekday: int) -> datetime:
    base = datetime.now(timezone.utc) + timedelta(days=3)
    diff = (target_weekday - base.weekday()) % 7
    return (base + timedelta(days=diff)).replace(hour=18, minute=0, second=0, microsecond=0)


def test_calculate_price_weekday_discounts():
    service = TicketService(AsyncMock(), AsyncMock())
    wednesday = _future_weekday(2)

    assert service.calculate_price(Decimal("500.00"), wednesday, DiscountType.NONE) == Decimal("500.00")
    assert service.calculate_price(Decimal("500.00"), wednesday, DiscountType.STUDENT) == Decimal("400.00")
    assert service.calculate_price(Decimal("500.00"), wednesday, DiscountType.PENSIONER) == Decimal("350.00")
    assert service.calculate_price(Decimal("500.00"), wednesday, DiscountType.CHILD) == Decimal("250.00")


def test_calculate_price_weekend_markup_and_discounts():
    service = TicketService(AsyncMock(), AsyncMock())
    saturday = _future_weekday(5)

    assert service.calculate_price(Decimal("500.00"), saturday, DiscountType.NONE) == Decimal("600.00")
    assert service.calculate_price(Decimal("500.00"), saturday, DiscountType.STUDENT) == Decimal("480.00")
    assert service.calculate_price(Decimal("500.00"), saturday, DiscountType.PENSIONER) == Decimal("420.00")
    assert service.calculate_price(Decimal("500.00"), saturday, DiscountType.CHILD) == Decimal("300.00")


async def test_create_ticket_books_seat_with_calculated_price():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    saturday = _future_weekday(5)
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        start_time=saturday,
        base_price=Decimal("500.00"),
        total_seats=20,
    )
    ticket_repo.get_active_by_session_and_seat.return_value = None
    ticket_repo.create.return_value = SimpleNamespace(id=10, final_price=Decimal("480.00"))

    service = TicketService(ticket_repo, session_repo)
    result = await service.create_ticket(
        TicketCreateRequest(session_id=1, seat_number=5, discount_type=DiscountType.STUDENT),
        user_id=7,
    )

    assert result.id == 10
    ticket_repo.create.assert_awaited_once_with(
        session_id=1,
        user_id=7,
        seat_number=5,
        discount_type="student",
        final_price=Decimal("480.00"),
        status="booked",
    )


async def test_create_ticket_taken_seat_raises():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        start_time=_future_weekday(2),
        base_price=Decimal("500.00"),
        total_seats=20,
    )
    ticket_repo.get_active_by_session_and_seat.return_value = SimpleNamespace(id=99)

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(SeatAlreadyTakenException):
        await service.create_ticket(
            TicketCreateRequest(session_id=1, seat_number=5, discount_type=DiscountType.NONE),
            user_id=7,
        )


async def test_create_ticket_invalid_seat_raises():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        start_time=_future_weekday(2),
        base_price=Decimal("500.00"),
        total_seats=10,
    )

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(InvalidSeatException):
        await service.create_ticket(
            TicketCreateRequest(session_id=1, seat_number=11, discount_type=DiscountType.NONE),
            user_id=7,
        )


async def test_create_ticket_past_session_raises():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        start_time=datetime.now(timezone.utc) - timedelta(hours=2),
        base_price=Decimal("500.00"),
        total_seats=10,
    )

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(SessionInPastException):
        await service.create_ticket(
            TicketCreateRequest(session_id=1, seat_number=1, discount_type=DiscountType.NONE),
            user_id=7,
        )


async def test_update_ticket_forbidden_for_other_user():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    ticket_repo.get_by_id.return_value = SimpleNamespace(id=1, user_id=2, session_id=1)

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(ForbiddenException):
        await service.update_ticket(
            1,
            TicketUpdateRequest(seat_number=3, discount_type=DiscountType.NONE, status=TicketStatus.PAID),
            current_user_id=7,
        )


async def test_delete_ticket_forbidden_for_other_user():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    ticket_repo.get_by_id.return_value = SimpleNamespace(id=1, user_id=2, session_id=1)

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(ForbiddenException):
        await service.delete_ticket(1, current_user_id=7)

    ticket_repo.delete.assert_not_awaited()


async def test_get_ticket_forbidden_for_other_user():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    ticket_repo.get_by_id.return_value = SimpleNamespace(id=1, user_id=2, session_id=1)

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(ForbiddenException):
        await service.get_ticket(1, current_user_id=7)


async def test_update_ticket_cancelled_cannot_be_rebooked():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    ticket = SimpleNamespace(
        id=1,
        user_id=7,
        session_id=1,
        seat_number=3,
        discount_type="none",
        status="cancelled",
        final_price=Decimal("500.00"),
    )
    ticket_repo.get_by_id.return_value = ticket
    ticket_repo.get_by_id_for_update.return_value = ticket
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        start_time=_future_weekday(2),
        base_price=Decimal("500.00"),
        total_seats=10,
    )

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(InvalidTicketStatusException):
        await service.update_ticket(
            1,
            TicketUpdateRequest(seat_number=3, discount_type=DiscountType.NONE, status=TicketStatus.BOOKED),
            current_user_id=7,
        )


async def test_update_ticket_paid_cannot_revert_or_change_seat():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    ticket = SimpleNamespace(
        id=1,
        user_id=7,
        session_id=1,
        seat_number=3,
        discount_type="none",
        status="paid",
        final_price=Decimal("500.00"),
    )
    ticket_repo.get_by_id.return_value = ticket
    ticket_repo.get_by_id_for_update.return_value = ticket
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        start_time=_future_weekday(2),
        base_price=Decimal("500.00"),
        total_seats=10,
    )

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(InvalidTicketStatusException):
        await service.update_ticket(
            1,
            TicketUpdateRequest(seat_number=3, discount_type=DiscountType.NONE, status=TicketStatus.BOOKED),
            current_user_id=7,
        )
    with pytest.raises(InvalidTicketStatusException):
        await service.update_ticket(
            1,
            TicketUpdateRequest(seat_number=4, discount_type=DiscountType.NONE, status=TicketStatus.PAID),
            current_user_id=7,
        )


async def test_delete_ticket_paid_and_past_raises():
    ticket_repo = AsyncMock()
    session_repo = AsyncMock()
    paid_ticket = SimpleNamespace(id=1, user_id=7, session_id=1, status="paid")
    ticket_repo.get_by_id.return_value = paid_ticket
    ticket_repo.get_by_id_for_update.return_value = paid_ticket
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        start_time=_future_weekday(2),
    )

    service = TicketService(ticket_repo, session_repo)
    with pytest.raises(InvalidTicketStatusException):
        await service.delete_ticket(1, current_user_id=7)

    booked_ticket = SimpleNamespace(id=2, user_id=7, session_id=2, status="booked")
    ticket_repo.get_by_id.return_value = booked_ticket
    ticket_repo.get_by_id_for_update.return_value = booked_ticket
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=2,
        start_time=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    with pytest.raises(SessionInPastException):
        await service.delete_ticket(2, current_user_id=7)
