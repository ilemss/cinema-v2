from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies import get_current_user, get_user_service
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserCreateRequest, UserResponse, UserUpdateRequest
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/", response_model=PaginatedResponse[UserResponse])
async def list_users(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None),
    _: User = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
):
    users, total = await service.list_users(page=page, size=size, search=search)
    items = [UserResponse.model_validate(user) for user in users]
    return PaginatedResponse[UserResponse].create(items=items, total=total, page=page, size=size)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    _: User = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
):
    return await service.get_user(user_id)


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserCreateRequest,
    _: User = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
):
    return await service.create_user(data)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    data: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
):
    return await service.update_user(user_id, data, current_user.id)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    service: UserService = Depends(get_user_service),
):
    await service.delete_user(user_id, current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
