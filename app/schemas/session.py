from datetime import datetime, timezone
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SessionCreateRequest(BaseModel):
    movie_id: int = Field(gt=0)
    hall_number: int = Field(gt=0, le=50)
    start_time: datetime
    base_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    total_seats: int = Field(gt=0, le=500)

    @field_validator("start_time")
    @classmethod
    def ensure_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class SessionUpdateRequest(BaseModel):
    movie_id: int = Field(gt=0)
    hall_number: int = Field(gt=0, le=50)
    start_time: datetime
    base_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    total_seats: int = Field(gt=0, le=500)

    @field_validator("start_time")
    @classmethod
    def ensure_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class SessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    movie_id: int
    hall_number: int
    start_time: datetime
    base_price: Decimal
    total_seats: int


class SessionSeatsResponse(BaseModel):
    session_id: int
    total_seats: int
    occupied_seats: list[int]
    available_seats: list[int]
