from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


USER_MENU = ReplyKeyboardMarkup(resize_keyboard=True)
USER_MENU.row(
    KeyboardButton("🛍 Категории"),
    KeyboardButton("📩 Запросить товар"),
)
USER_MENU.row(
    KeyboardButton("🧺 Корзина"),
    KeyboardButton("💳 Баланс"),
)
USER_MENU.row(
    KeyboardButton("🧾 История"),
    KeyboardButton("🆘 Поддержка"),
)


ADMIN_EXTRA = ReplyKeyboardMarkup(resize_keyboard=True)
ADMIN_EXTRA.row(
    KeyboardButton("👥 Пользователи"),
    KeyboardButton("💼 Баланс админа"),
)
ADMIN_EXTRA.row(
    KeyboardButton("📦 Товары"),
    KeyboardButton("🗂 Категории"),
)


def build_main_menu(is_admin: bool) -> ReplyKeyboardMarkup:
    if not is_admin:
        return USER_MENU
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    for row in USER_MENU.keyboard:
        markup.row(*(KeyboardButton(btn.text) for btn in row))
    for row in ADMIN_EXTRA.keyboard:
        markup.row(*(KeyboardButton(btn.text) for btn in row))
    return markup
