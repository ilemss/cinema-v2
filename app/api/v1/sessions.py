from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies import get_current_user, get_session_service
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.session import (
    SessionCreateRequest,
    SessionResponse,
    SessionSeatsResponse,
    SessionUpdateRequest,
)
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("/", response_model=PaginatedResponse[SessionResponse])
async def list_sessions(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    movie_id: int | None = Query(None, gt=0),
    hall_number: int | None = Query(None, gt=0),
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    max_price: Decimal | None = Query(None, gt=0),
    service: SessionService = Depends(get_session_service),
):
    sessions, total = await service.list_sessions(
        page=page,
        size=size,
        movie_id=movie_id,
        hall_number=hall_number,
        date_from=date_from,
        date_to=date_to,
        max_price=max_price,
    )
    items = [SessionResponse.model_validate(session) for session in sessions]
    return PaginatedResponse[SessionResponse].create(items=items, total=total, page=page, size=size)


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: int,
    service: SessionService = Depends(get_session_service),
):
    return await service.get_session(session_id)


@router.get("/{session_id}/seats", response_model=SessionSeatsResponse)
async def get_session_seats(
    session_id: int,
    service: SessionService = Depends(get_session_service),
):
    return await service.get_seats(session_id)


@router.post("/", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    data: SessionCreateRequest,
    _: User = Depends(get_current_user),
    service: SessionService = Depends(get_session_service),
):
    return await service.create_session(data)


@router.put("/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: int,
    data: SessionUpdateRequest,
    _: User = Depends(get_current_user),
    service: SessionService = Depends(get_session_service),
):
    return await service.update_session(session_id, data)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: int,
    _: User = Depends(get_current_user),
    service: SessionService = Depends(get_session_service),
):
    await service.delete_session(session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
