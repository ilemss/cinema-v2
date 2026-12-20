from decimal import Decimal

from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies import get_current_user, get_movie_service
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.movie import MovieCreateRequest, MovieResponse, MovieUpdateRequest
from app.services.movie_service import MovieService

router = APIRouter(prefix="/movies", tags=["movies"])


@router.get("/", response_model=PaginatedResponse[MovieResponse])
async def list_movies(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    genre: str | None = Query(None),
    year_from: int | None = Query(None, ge=1888, le=2100),
    year_to: int | None = Query(None, ge=1888, le=2100),
    min_rating: Decimal | None = Query(None, ge=0, le=10),
    service: MovieService = Depends(get_movie_service),
):
    movies, total = await service.list_movies(
        page=page,
        size=size,
        search=search,
        genre=genre,
        year_from=year_from,
        year_to=year_to,
        min_rating=min_rating,
    )
    items = [MovieResponse.model_validate(movie) for movie in movies]
    return PaginatedResponse[MovieResponse].create(items=items, total=total, page=page, size=size)


@router.get("/{movie_id}", response_model=MovieResponse)
async def get_movie(
    movie_id: int,
    service: MovieService = Depends(get_movie_service),
):
    return await service.get_movie(movie_id)


@router.post("/", response_model=MovieResponse, status_code=status.HTTP_201_CREATED)
async def create_movie(
    data: MovieCreateRequest,
    _: User = Depends(get_current_user),
    service: MovieService = Depends(get_movie_service),
):
    return await service.create_movie(data)


@router.put("/{movie_id}", response_model=MovieResponse)
async def update_movie(
    movie_id: int,
    data: MovieUpdateRequest,
    _: User = Depends(get_current_user),
    service: MovieService = Depends(get_movie_service),
):
    return await service.update_movie(movie_id, data)


@router.delete("/{movie_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_movie(
    movie_id: int,
    _: User = Depends(get_current_user),
    service: MovieService = Depends(get_movie_service),
):
    await service.delete_movie(movie_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{movie_id}/rating", response_model=MovieResponse)
async def sync_movie_rating(
    movie_id: int,
    _: User = Depends(get_current_user),
    service: MovieService = Depends(get_movie_service),
):
    return await service.sync_rating(movie_id)
