import re
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MovieCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    genre: str = Field(min_length=1, max_length=100)
    release_year: int = Field(ge=1888, le=2100)
    duration_minutes: int = Field(gt=0, le=1000)
    imdb_id: str | None = Field(default=None, max_length=20)
    fetch_rating: bool = False

    @field_validator("title", "genre")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Поле не может быть пустым")
        return cleaned

    @field_validator("imdb_id")
    @classmethod
    def validate_imdb_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not re.fullmatch(r"tt\d{5,12}", cleaned):
            raise ValueError("imdb_id должен быть в формате tt1234567")
        return cleaned


class MovieUpdateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    genre: str = Field(min_length=1, max_length=100)
    release_year: int = Field(ge=1888, le=2100)
    duration_minutes: int = Field(gt=0, le=1000)
    imdb_id: str | None = Field(default=None, max_length=20)

    @field_validator("title", "genre")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Поле не может быть пустым")
        return cleaned

    @field_validator("imdb_id")
    @classmethod
    def validate_imdb_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not re.fullmatch(r"tt\d{5,12}", cleaned):
            raise ValueError("imdb_id должен быть в формате tt1234567")
        return cleaned


class MovieResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    genre: str
    release_year: int
    duration_minutes: int
    imdb_id: str | None
    imdb_rating: Decimal | None
    poster_key: str | None
    created_at: datetime


class PosterResponse(BaseModel):
    movie_id: int
    key: str
    url: str
