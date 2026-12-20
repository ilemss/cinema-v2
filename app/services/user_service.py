import asyncio

from app.core.exceptions import (
    ForbiddenException,
    UserAlreadyExistsException,
    UserNotFoundException,
)
from app.core.security import hash_password
from app.models.user import User
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreateRequest, UserUpdateRequest


class UserService:
    def __init__(
        self,
        user_repo: UserRepository,
        refresh_token_repo: RefreshTokenRepository,
    ) -> None:
        self.user_repo = user_repo
        self.refresh_token_repo = refresh_token_repo

    async def list_users(self, page: int, size: int, search: str | None = None) -> tuple[list[User], int]:
        return await self.user_repo.list_users(page=page, size=size, search=search)

    async def get_user(self, user_id: int) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundException(user_id)
        return user

    async def create_user(self, data: UserCreateRequest) -> User:
        if await self.user_repo.get_by_username(data.username):
            raise UserAlreadyExistsException("username", data.username)
        if await self.user_repo.get_by_email(data.email):
            raise UserAlreadyExistsException("email", data.email)
        hashed = await asyncio.to_thread(hash_password, data.password)
        return await self.user_repo.create(data.username, str(data.email), hashed)

    async def update_user(self, user_id: int, data: UserUpdateRequest, current_user_id: int) -> User:
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundException(user_id)
        if user.id != current_user_id:
            raise ForbiddenException("Можно редактировать только свой профиль")
        if data.username != user.username and await self.user_repo.get_by_username(data.username):
            raise UserAlreadyExistsException("username", data.username)
        if str(data.email) != user.email and await self.user_repo.get_by_email(str(data.email)):
            raise UserAlreadyExistsException("email", str(data.email))
        hashed = await asyncio.to_thread(hash_password, data.password) if data.password else None
        updated = await self.user_repo.update(user, data.username, str(data.email), hashed)
        if hashed is not None:
            await self.refresh_token_repo.revoke_all_for_user(user.id)
        return updated

    async def delete_user(self, user_id: int, current_user_id: int) -> None:
        user = await self.user_repo.get_by_id(user_id)
        if user is None:
            raise UserNotFoundException(user_id)
        if user.id != current_user_id:
            raise ForbiddenException("Можно удалить только свой профиль")
        await self.user_repo.delete(user)
