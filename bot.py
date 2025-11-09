import asyncio

from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.utils import executor

from app.config import load_config
from app.database import Database
from app.handlers import register_handlers


def build_dispatcher(config, db: Database) -> Dispatcher:
    storage = MemoryStorage()
    bot = Bot(token=config.bot_token, parse_mode=types.ParseMode.HTML)
    dp = Dispatcher(bot, storage=storage)
    bot["db"] = db
    bot["config"] = config
    register_handlers(dp)
    return dp


async def on_startup(dp: Dispatcher):
    db: Database = dp.bot.get("db")
    await db.setup()
    await dp.bot.set_my_commands(
        [
            types.BotCommand(command="start", description="Запустить бота"),
            types.BotCommand(command="help", description="Помощь"),
        ]
    )


async def on_shutdown(dp: Dispatcher):
    db: Database = dp.bot.get("db")
    await db.close()


def main() -> None:
    config = load_config()
    db = Database(config.database_path)
    dp = build_dispatcher(config, db)
    executor.start_polling(dp, skip_updates=True, on_startup=on_startup, on_shutdown=on_shutdown)


if __name__ == "__main__":
    main()
