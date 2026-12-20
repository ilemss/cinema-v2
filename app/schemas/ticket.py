from datetime import datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class DiscountType(str, Enum):
    NONE = "none"
    STUDENT = "student"
    CHILD = "child"
    PENSIONER = "pensioner"


class TicketStatus(str, Enum):
    BOOKED = "booked"
    PAID = "paid"
    CANCELLED = "cancelled"


class TicketCreateRequest(BaseModel):
    session_id: int = Field(gt=0)
    seat_number: int = Field(gt=0)
    discount_type: DiscountType = DiscountType.NONE


class TicketUpdateRequest(BaseModel):
    seat_number: int = Field(gt=0)
    discount_type: DiscountType = DiscountType.NONE
    status: TicketStatus = TicketStatus.BOOKED


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    session_id: int
    user_id: int
    seat_number: int
    discount_type: DiscountType
    final_price: Decimal
    status: TicketStatus
    created_at: datetime
