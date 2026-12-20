from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import (
    InvalidSeatException,
    SessionHasTicketsException,
    SessionInPastException,
    SessionTimeConflictException,
)
from app.schemas.session import SessionCreateRequest, SessionUpdateRequest
from app.services.session_service import SessionService


async def test_create_session_ok():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    movie_repo.get_by_id.return_value = SimpleNamespace(id=1, duration_minutes=120)
    session_repo.list_hall_sessions_with_duration.return_value = []
    start = datetime.now(timezone.utc) + timedelta(days=2)
    created = SimpleNamespace(id=1, movie_id=1, hall_number=1, start_time=start, base_price=Decimal("400.00"), total_seats=30)
    session_repo.create.return_value = created

    service = SessionService(session_repo, movie_repo)
    result = await service.create_session(
        SessionCreateRequest(movie_id=1, hall_number=1, start_time=start, base_price=Decimal("400.00"), total_seats=30)
    )

    assert result == created
    session_repo.create.assert_awaited_once()


async def test_create_session_in_past_raises():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    movie_repo.get_by_id.return_value = SimpleNamespace(id=1, duration_minutes=120)

    service = SessionService(session_repo, movie_repo)
    with pytest.raises(SessionInPastException):
        await service.create_session(
            SessionCreateRequest(
                movie_id=1,
                hall_number=1,
                start_time=datetime.now(timezone.utc) - timedelta(hours=1),
                base_price=Decimal("400.00"),
                total_seats=30,
            )
        )


async def test_create_session_overlap_in_same_hall_raises():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    movie_repo.get_by_id.return_value = SimpleNamespace(id=1, duration_minutes=120)
    existing_start = datetime.now(timezone.utc) + timedelta(days=2)
    session_repo.list_hall_sessions_with_duration.return_value = [
        (SimpleNamespace(id=5, start_time=existing_start), 120)
    ]

    service = SessionService(session_repo, movie_repo)
    with pytest.raises(SessionTimeConflictException):
        await service.create_session(
            SessionCreateRequest(
                movie_id=1,
                hall_number=1,
                start_time=existing_start + timedelta(minutes=45),
                base_price=Decimal("400.00"),
                total_seats=30,
            )
        )


async def test_update_session_cannot_shrink_below_occupied_seat():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    start = datetime.now(timezone.utc) + timedelta(days=2)
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        movie_id=1,
        hall_number=1,
        start_time=start,
        base_price=Decimal("450.00"),
        total_seats=20,
    )
    movie_repo.get_by_id.return_value = SimpleNamespace(id=1, duration_minutes=100)
    session_repo.list_hall_sessions_with_duration.return_value = []
    session_repo.get_occupied_seats.return_value = [2, 15]

    service = SessionService(session_repo, movie_repo)
    with pytest.raises(InvalidSeatException):
        await service.update_session(
            1,
            SessionUpdateRequest(
                movie_id=1,
                hall_number=1,
                start_time=start,
                base_price=Decimal("450.00"),
                total_seats=10,
            ),
        )


async def test_delete_session_with_active_tickets_raises():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(id=1)
    session_repo.get_occupied_seats.return_value = [1]

    service = SessionService(session_repo, movie_repo)
    with pytest.raises(SessionHasTicketsException):
        await service.delete_session(1)

    session_repo.delete.assert_not_awaited()


async def test_delete_session_cleans_cancelled_tickets_first():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    session = SimpleNamespace(id=1)
    session_repo.get_by_id_for_update.return_value = session
    session_repo.get_occupied_seats.return_value = []

    service = SessionService(session_repo, movie_repo)
    await service.delete_session(1)

    session_repo.delete_cancelled_tickets.assert_awaited_once_with(1)
    session_repo.delete.assert_awaited_once_with(session)


async def test_get_seats_returns_occupied_and_available():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    session_repo.get_by_id.return_value = SimpleNamespace(id=1, total_seats=5)
    session_repo.get_occupied_seats.return_value = [2, 4]

    service = SessionService(session_repo, movie_repo)
    seats = await service.get_seats(1)

    assert seats["occupied_seats"] == [2, 4]
    assert seats["available_seats"] == [1, 3, 5]


async def test_update_session_with_tickets_rejects_price_change():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    start = datetime.now(timezone.utc) + timedelta(days=2)
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        movie_id=1,
        hall_number=1,
        start_time=start,
        base_price=Decimal("400.00"),
        total_seats=20,
    )
    movie_repo.get_by_id.return_value = SimpleNamespace(id=1, duration_minutes=100)
    session_repo.get_occupied_seats.return_value = [1]

    service = SessionService(session_repo, movie_repo)
    with pytest.raises(SessionHasTicketsException):
        await service.update_session(
            1,
            SessionUpdateRequest(
                movie_id=1,
                hall_number=1,
                start_time=start,
                base_price=Decimal("200.00"),
                total_seats=20,
            ),
        )


async def test_update_past_session_raises():
    session_repo = AsyncMock()
    movie_repo = AsyncMock()
    past = datetime.now(timezone.utc) - timedelta(hours=2)
    session_repo.get_by_id_for_update.return_value = SimpleNamespace(
        id=1,
        movie_id=1,
        hall_number=1,
        start_time=past,
        base_price=Decimal("400.00"),
        total_seats=20,
    )

    service = SessionService(session_repo, movie_repo)
    with pytest.raises(SessionInPastException):
        await service.update_session(
            1,
            SessionUpdateRequest(
                movie_id=1,
                hall_number=1,
                start_time=datetime.now(timezone.utc) + timedelta(days=2),
                base_price=Decimal("400.00"),
                total_seats=20,
            ),
        )
