from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import (
    InvalidCredentialsException,
    InvalidTokenException,
    UserAlreadyExistsException,
)
from app.core.security import create_access_token, create_refresh_token, hash_password, hash_token, verify_password
from app.schemas.auth import RegisterRequest
from app.services.auth_service import AuthService


async def test_register_creates_user_with_hashed_password():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    user_repo.get_by_username.return_value = None
    user_repo.get_by_email.return_value = None
    created = SimpleNamespace(id=1, username="alice", email="alice@example.com")
    user_repo.create.return_value = created

    service = AuthService(user_repo, refresh_repo)
    result = await service.register(
        RegisterRequest(username="alice", email="alice@example.com", password="secret123")
    )

    assert result == created
    args = user_repo.create.call_args.args
    assert args[0] == "alice"
    assert args[1] == "alice@example.com"
    assert args[2] != "secret123"


async def test_register_duplicate_username_raises():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    user_repo.get_by_username.return_value = SimpleNamespace(id=1, username="alice")

    service = AuthService(user_repo, refresh_repo)
    with pytest.raises(UserAlreadyExistsException):
        await service.register(
            RegisterRequest(username="alice", email="alice@example.com", password="secret123")
        )


async def test_login_returns_tokens_and_stores_refresh_hash():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    user = SimpleNamespace(
        id=1,
        username="alice",
        email="alice@example.com",
        hashed_password=hash_password("secret123"),
    )
    user_repo.get_by_username.return_value = user

    service = AuthService(user_repo, refresh_repo)
    tokens = await service.login("alice", "secret123")

    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    refresh_repo.create.assert_awaited_once()
    stored_user_id, stored_hash, _ = refresh_repo.create.call_args.args
    assert stored_user_id == 1
    assert stored_hash == hash_token(tokens["refresh_token"])


async def test_login_wrong_password_raises():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    user_repo.get_by_username.return_value = SimpleNamespace(
        id=1,
        username="alice",
        hashed_password=hash_password("secret123"),
    )

    service = AuthService(user_repo, refresh_repo)
    with pytest.raises(InvalidCredentialsException):
        await service.login("alice", "wrongpass")


async def test_refresh_rotates_token():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    old_token, expires_at = create_refresh_token({"sub": "alice", "user_id": 1})
    stored = SimpleNamespace(
        id=10,
        user_id=1,
        token_hash=hash_token(old_token),
        expires_at=expires_at,
        revoked=False,
    )
    refresh_repo.get_by_token_hash_for_update.return_value = stored
    user_repo.get_by_id.return_value = SimpleNamespace(id=1, username="alice")

    service = AuthService(user_repo, refresh_repo)
    new_tokens = await service.refresh(old_token)

    refresh_repo.rotate.assert_awaited_once()
    rotate_kwargs = refresh_repo.rotate.call_args.kwargs
    assert rotate_kwargs["old_token"] == stored
    assert rotate_kwargs["user_id"] == 1
    assert rotate_kwargs["new_token_hash"] == hash_token(new_tokens["refresh_token"])
    assert new_tokens["refresh_token"] != old_token


async def test_refresh_reused_token_revokes_all_user_tokens():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    old_token, _ = create_refresh_token({"sub": "alice", "user_id": 1})
    stored = SimpleNamespace(
        id=10,
        user_id=1,
        token_hash=hash_token(old_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        revoked=True,
    )
    refresh_repo.get_by_token_hash_for_update.return_value = stored

    service = AuthService(user_repo, refresh_repo)
    with pytest.raises(InvalidTokenException):
        await service.refresh(old_token)

    refresh_repo.get_by_token_hash_for_update.assert_awaited_once()
    refresh_repo.revoke_all_for_user.assert_awaited_once_with(1)


async def test_get_user_from_access_token_uses_user_id():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    expected = SimpleNamespace(id=7, username="new_name")
    user_repo.get_by_id.return_value = expected
    token = create_access_token({"sub": "old_name", "user_id": 7})

    service = AuthService(user_repo, refresh_repo)
    user = await service.get_user_from_access_token(token)

    assert user == expected
    user_repo.get_by_id.assert_awaited_once_with(7)
    user_repo.get_by_username.assert_not_awaited()


def test_verify_password_over_72_bytes_returns_false():
    hashed = hash_password("secret123")
    assert verify_password("a" * 80, hashed) is False
    assert verify_password("ф" * 40, hashed) is False
