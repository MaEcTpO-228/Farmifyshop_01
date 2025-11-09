from aiogram import Dispatcher

from . import admin, users


def register_handlers(dp: Dispatcher) -> None:
    admin.register(dp)
    users.register(dp)
