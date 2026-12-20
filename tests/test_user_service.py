from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.exceptions import ForbiddenException
from app.schemas.user import UserUpdateRequest
from app.services.user_service import UserService


async def test_update_user_password_revokes_refresh_tokens():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    user = SimpleNamespace(id=1, username="alice", email="alice@example.com")
    user_repo.get_by_id.return_value = user
    user_repo.update.return_value = user

    service = UserService(user_repo, refresh_repo)
    await service.update_user(
        1,
        UserUpdateRequest(username="alice", email="alice@example.com", password="new_password_123"),
        current_user_id=1,
    )

    user_repo.update.assert_awaited_once()
    refresh_repo.revoke_all_for_user.assert_awaited_once_with(1)


async def test_update_user_without_password_keeps_refresh_tokens():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    user = SimpleNamespace(id=1, username="alice", email="alice@example.com")
    user_repo.get_by_id.return_value = user
    user_repo.get_by_username.return_value = None
    user_repo.update.return_value = user

    service = UserService(user_repo, refresh_repo)
    await service.update_user(
        1,
        UserUpdateRequest(username="alice2", email="alice@example.com", password=None),
        current_user_id=1,
    )

    refresh_repo.revoke_all_for_user.assert_not_awaited()


async def test_update_other_user_forbidden():
    user_repo = AsyncMock()
    refresh_repo = AsyncMock()
    user_repo.get_by_id.return_value = SimpleNamespace(id=2, username="bob", email="bob@example.com")

    service = UserService(user_repo, refresh_repo)
    with pytest.raises(ForbiddenException):
        await service.update_user(
            2,
            UserUpdateRequest(username="bob2", email="bob@example.com"),
            current_user_id=1,
        )
