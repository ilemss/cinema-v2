import asyncio
from datetime import datetime, timezone

from app.core.exceptions import (
    InvalidCredentialsException,
    InvalidTokenException,
    UserAlreadyExistsException,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.user import User
from app.repositories.refresh_token_repository import RefreshTokenRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest


class AuthService:
    def __init__(
        self,
        user_repo: UserRepository,
        refresh_token_repo: RefreshTokenRepository,
    ) -> None:
        self.user_repo = user_repo
        self.refresh_token_repo = refresh_token_repo

    async def register(self, data: RegisterRequest) -> User:
        if await self.user_repo.get_by_username(data.username):
            raise UserAlreadyExistsException("username", data.username)
        if await self.user_repo.get_by_email(data.email):
            raise UserAlreadyExistsException("email", data.email)
        hashed = await asyncio.to_thread(hash_password, data.password)
        return await self.user_repo.create(data.username, str(data.email), hashed)

    async def login(self, username: str, password: str) -> dict[str, str]:
        user = await self.user_repo.get_by_username(username)
        if not user or not await asyncio.to_thread(verify_password, password, user.hashed_password):
            raise InvalidCredentialsException()
        return await self._issue_tokens(user)

    async def refresh(self, refresh_token: str) -> dict[str, str]:
        decode_token(refresh_token, expected_type="refresh")
        token_hash = hash_token(refresh_token)
        stored = await self.refresh_token_repo.get_by_token_hash_for_update(token_hash)
        if stored is None:
            raise InvalidTokenException("Refresh-токен не найден")
        if stored.revoked:
            await self.refresh_token_repo.revoke_all_for_user(stored.user_id)
            raise InvalidTokenException("Refresh-токен уже был использован")
        expires_at = stored.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            await self.refresh_token_repo.revoke(stored)
            raise InvalidTokenException("Срок действия refresh-токена истёк")
        user = await self.user_repo.get_by_id(stored.user_id)
        if user is None:
            raise InvalidTokenException()
        token_data = {"sub": user.username, "user_id": user.id}
        access_token = create_access_token(token_data)
        new_refresh_token, new_expires_at = create_refresh_token(token_data)
        await self.refresh_token_repo.rotate(
            old_token=stored,
            user_id=user.id,
            new_token_hash=hash_token(new_refresh_token),
            expires_at=new_expires_at,
        )
        return {
            "access_token": access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
        }

    async def logout(self, refresh_token: str, current_user_id: int) -> None:
        decode_token(refresh_token, expected_type="refresh")
        stored = await self.refresh_token_repo.get_by_token_hash(hash_token(refresh_token))
        if stored is None or stored.user_id != current_user_id or stored.revoked:
            raise InvalidTokenException("Refresh-токен недействителен")
        await self.refresh_token_repo.revoke(stored)

    async def get_user_from_access_token(self, token: str) -> User:
        payload = decode_token(token, expected_type="access")
        user_id = payload.get("user_id")
        if user_id is not None:
            user = await self.user_repo.get_by_id(user_id)
        else:
            user = await self.user_repo.get_by_username(payload.get("sub"))
        if user is None:
            raise InvalidTokenException()
        return user

    async def _issue_tokens(self, user: User) -> dict[str, str]:
        token_data = {"sub": user.username, "user_id": user.id}
        access_token = create_access_token(token_data)
        refresh_token, expires_at = create_refresh_token(token_data)
        await self.refresh_token_repo.create(user.id, hash_token(refresh_token), expires_at)
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
        }
