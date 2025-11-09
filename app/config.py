from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List

from dotenv import load_dotenv


def load_config() -> "Config":
    load_dotenv()
    token = os.getenv("BOT_TOKEN")
    if not token:
        raise RuntimeError("BOT_TOKEN environment variable is required")
    admin_ids_raw = os.getenv("ADMIN_IDS", "")
    admin_ids: List[int] = []
    for chunk in admin_ids_raw.replace(";", ",").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            admin_ids.append(int(chunk))
        except ValueError:
            raise RuntimeError("ADMIN_IDS must contain integers separated by comma")
    support_username = os.getenv("SUPPORT_USERNAME", "")
    database_path = os.getenv("DATABASE_PATH", "data/bot.sqlite3")
    payment_instructions_crypto = os.getenv(
        "PAYMENT_INSTRUCTIONS_CRYPTO",
        "Отправьте сумму на указанный криптокошелёк и приложите TX ID оператору.",
    )
    payment_instructions_card = os.getenv(
        "PAYMENT_INSTRUCTIONS_CARD",
        "Пополните баланс переводом на карту и сообщите сумму оператору.",
    )
    return Config(
        bot_token=token,
        admin_ids=admin_ids,
        support_username=support_username,
        database_path=database_path,
        payment_instructions_crypto=payment_instructions_crypto,
        payment_instructions_card=payment_instructions_card,
    )


@dataclass
class Config:
    bot_token: str
    admin_ids: List[int]
    support_username: str
    database_path: str
    payment_instructions_crypto: str
    payment_instructions_card: str
