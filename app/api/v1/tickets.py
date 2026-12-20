from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies import get_current_user, get_ticket_service
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.ticket import (
    DiscountType,
    TicketCreateRequest,
    TicketResponse,
    TicketStatus,
    TicketUpdateRequest,
)
from app.services.ticket_service import TicketService

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.get("/", response_model=PaginatedResponse[TicketResponse])
async def list_tickets(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    session_id: int | None = Query(None, gt=0),
    ticket_status: TicketStatus | None = Query(None, alias="status"),
    discount_type: DiscountType | None = Query(None),
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service),
):
    tickets, total = await service.list_tickets(
        page=page,
        size=size,
        session_id=session_id,
        user_id=current_user.id,
        status=ticket_status,
        discount_type=discount_type,
    )
    items = [TicketResponse.model_validate(ticket) for ticket in tickets]
    return PaginatedResponse[TicketResponse].create(items=items, total=total, page=page, size=size)


@router.get("/{ticket_id}", response_model=TicketResponse)
async def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service),
):
    return await service.get_ticket(ticket_id, current_user.id)


@router.post("/", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
async def create_ticket(
    data: TicketCreateRequest,
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service),
):
    return await service.create_ticket(data, current_user.id)


@router.put("/{ticket_id}", response_model=TicketResponse)
async def update_ticket(
    ticket_id: int,
    data: TicketUpdateRequest,
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service),
):
    return await service.update_ticket(ticket_id, data, current_user.id)


@router.delete("/{ticket_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    service: TicketService = Depends(get_ticket_service),
):
    await service.delete_ticket(ticket_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
