from typing import Iterable

from aiogram import types


def is_admin(message: types.Message, admin_ids: Iterable[int]) -> bool:
    return message.from_user and message.from_user.id in admin_ids


def mention_user(user: types.User) -> str:
    if user.username:
        return f"@{user.username}"
    return user.full_name
