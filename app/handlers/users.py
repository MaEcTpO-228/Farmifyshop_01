from __future__ import annotations

import json
from typing import Dict, List, Union

from aiogram import Dispatcher, types
from aiogram.dispatcher.filters import CommandStart, Text
from aiogram.utils.exceptions import BadRequest, MessageNotModified

from app.config import Config
from app.database import Database
from app.keyboards.inline import (
    cart_keyboard,
    categories_keyboard,
    order_detail_keyboard,
    product_actions_keyboard,
    products_keyboard,
)
from app.keyboards.main import build_main_menu
from app.utils.stock import send_payload
from app.utils.texts import format_balance, format_cart, format_product


async def get_db(message_or_call: Union[types.Message, types.CallbackQuery]) -> Database:
    return message_or_call.bot.get("db")


async def get_config(message_or_call: Union[types.Message, types.CallbackQuery]) -> Config:
    return message_or_call.bot.get("config")


async def edit_message_text(message: types.Message, text: str, reply_markup=None) -> None:
    try:
        if message.content_type == types.ContentType.PHOTO:
            await message.edit_caption(text, reply_markup=reply_markup)
        else:
            await message.edit_text(text, reply_markup=reply_markup)
    except MessageNotModified:
        pass
    except BadRequest:
        await message.answer(text, reply_markup=reply_markup)


async def ensure_user(message: types.Message) -> Dict[str, any]:
    db = await get_db(message)
    user = await db.upsert_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.full_name,
    )
    return user


async def cmd_start(message: types.Message) -> None:
    config = await get_config(message)
    db = await get_db(message)
    user = await db.upsert_user(
        message.from_user.id,
        message.from_user.username,
        message.from_user.full_name,
    )
    is_user_admin = message.from_user.id in config.admin_ids
    menu = build_main_menu(is_user_admin)
    await message.answer(
        "Добро пожаловать в магазин! Используйте кнопки ниже для навигации.",
        reply_markup=menu,
    )


async def show_categories(message: types.Message) -> None:
    db = await get_db(message)
    config = await get_config(message)
    categories = await db.list_categories()
    if not categories:
        if message.from_user.id in config.admin_ids:
            await message.answer(
                "Категории пока не созданы. Используйте админ-панель, чтобы добавить первую.",
                reply_markup=build_main_menu(True),
            )
        else:
            await message.answer("Категории пока отсутствуют. Загляните позже!")
        return
    await message.answer(
        "Выберите категорию:",
        reply_markup=categories_keyboard(categories),
    )


async def categories_callback(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    data = call.data.split(":")
    if len(data) < 2:
        return
    category_id = int(data[1])
    category = await db.get_category(category_id)
    if not category:
        await call.message.edit_text("Категория не найдена или была удалена.")
        return
    products = await db.list_products_by_category(category_id)
    text = f"<b>{category['title']}</b>\n\n{category.get('description') or 'Описание отсутствует.'}"
    if category.get("photo_file_id"):
        try:
            await call.message.edit_media(
                types.InputMediaPhoto(category["photo_file_id"], caption=text),
                reply_markup=products_keyboard(products, category_id),
            )
        except BadRequest:
            await call.message.answer_photo(
                category["photo_file_id"],
                caption=text,
                reply_markup=products_keyboard(products, category_id),
            )
    else:
        await edit_message_text(call.message, text, reply_markup=products_keyboard(products, category_id))


async def back_to_categories(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    categories = await db.list_categories()
    if not categories:
        await call.message.edit_text("Категории отсутствуют.")
        return
    await edit_message_text(
        call.message,
        "Выберите категорию:",
        reply_markup=categories_keyboard(categories),
    )


async def back_to_category(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    _, _, category_id_raw = call.data.split(":")
    category_id = int(category_id_raw)
    category = await db.get_category(category_id)
    if not category:
        await call.message.edit_text("Категория не найдена.")
        return
    products = await db.list_products_by_category(category_id)
    text = f"<b>{category['title']}</b>\n\n{category.get('description') or 'Описание отсутствует.'}"
    if category.get("photo_file_id"):
        try:
            await call.message.edit_media(
                types.InputMediaPhoto(category["photo_file_id"], caption=text),
                reply_markup=products_keyboard(products, category_id),
            )
        except BadRequest:
            await call.message.answer_photo(
                category["photo_file_id"],
                caption=text,
                reply_markup=products_keyboard(products, category_id),
            )
    else:
        await edit_message_text(call.message, text, reply_markup=products_keyboard(products, category_id))


async def show_product(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    data = call.data.split(":")
    product_id = int(data[1])
    product = await db.get_product(product_id)
    if not product:
        await call.message.edit_text("Товар не найден.")
        return
    stock_count = await db.count_product_stock(product_id)
    user = await db.get_user_by_tg_id(call.from_user.id)
    cart_item = await db.get_cart_item(user["id"], product_id) if user else None
    quantity_in_cart = cart_item["quantity"] if cart_item else 0
    text = format_product(product, stock_count)
    keyboard = product_actions_keyboard(product_id, quantity_in_cart, stock_count > 0)
    if product.get("photo_file_id"):
        try:
            await call.message.edit_media(
                types.InputMediaPhoto(product["photo_file_id"], caption=text),
                reply_markup=keyboard,
            )
        except BadRequest:
            await call.message.answer_photo(
                product["photo_file_id"],
                caption=text,
                reply_markup=keyboard,
            )
    else:
        await edit_message_text(call.message, text, reply_markup=keyboard)


async def handle_cart_open(call_or_message):
    if isinstance(call_or_message, types.CallbackQuery):
        call = call_or_message
        await call.answer()
        db = await get_db(call)
        user = await db.get_user_by_tg_id(call.from_user.id)
        if not user:
            return
        cart = await db.get_cart(user["id"])
        text = format_cart(cart)
        if isinstance(call.message, types.Message):
            await edit_message_text(call.message, text, reply_markup=cart_keyboard(cart))
    else:
        message = call_or_message
        db = await get_db(message)
        user = await ensure_user(message)
        cart = await db.get_cart(user["id"])
        await message.answer(text=format_cart(cart), reply_markup=cart_keyboard(cart))


async def cart_add(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    user = await db.get_user_by_tg_id(call.from_user.id)
    if not user:
        return
    product_id = int(call.data.split(":")[2])
    product = await db.get_product(product_id)
    if not product:
        await call.message.answer("Товар не найден.")
        return
    stock = await db.count_product_stock(product_id)
    reserved = await db.product_reserved_quantity(product_id)
    if stock - reserved <= 0:
        await call.answer("Нет свободного товара", show_alert=True)
        return
    await db.add_to_cart(user["id"], product_id, 1)
    await update_cart_or_product_view(call, product_id)


async def cart_remove_one(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    user = await db.get_user_by_tg_id(call.from_user.id)
    if not user:
        return
    product_id = int(call.data.split(":")[2])
    await db.add_to_cart(user["id"], product_id, -1)
    await update_cart_or_product_view(call, product_id)


async def cart_remove_all(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    user = await db.get_user_by_tg_id(call.from_user.id)
    if not user:
        return
    product_id = int(call.data.split(":")[2])
    await db.remove_product_from_cart(user["id"], product_id)
    await update_cart_or_product_view(call, product_id)


async def update_cart_or_product_view(call: types.CallbackQuery, product_id: int) -> None:
    message = call.message
    db = await get_db(call)
    user = await db.get_user_by_tg_id(call.from_user.id)
    if not user:
        return
    if call.data.startswith("cart:") and message:
        cart_text_marker = (message.text or "") + (message.caption or "")
        if "Корзина" in cart_text_marker:
            cart = await db.get_cart(user["id"])
            await edit_message_text(message, format_cart(cart), reply_markup=cart_keyboard(cart))
        else:
            product = await db.get_product(product_id)
            if not product:
                await edit_message_text(message, "Товар удалён")
                return
            stock_count = await db.count_product_stock(product_id)
            cart_item = await db.get_cart_item(user["id"], product_id)
            quantity_in_cart = cart_item["quantity"] if cart_item else 0
            text = format_product(product, stock_count)
            keyboard = product_actions_keyboard(product_id, quantity_in_cart, stock_count > 0)
            if product.get("photo_file_id"):
                try:
                    await message.edit_media(
                        types.InputMediaPhoto(product["photo_file_id"], caption=text),
                        reply_markup=keyboard,
                    )
                except BadRequest:
                    await message.answer_photo(
                        product["photo_file_id"],
                        caption=text,
                        reply_markup=keyboard,
                    )
            else:
                await edit_message_text(message, text, reply_markup=keyboard)


async def cart_clear(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    user = await db.get_user_by_tg_id(call.from_user.id)
    if not user:
        return
    await db.clear_cart(user["id"])
    cart = await db.get_cart(user["id"])
    await edit_message_text(call.message, format_cart(cart), reply_markup=cart_keyboard(cart))


async def process_checkout(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    config = await get_config(call)
    user = await db.get_user_by_tg_id(call.from_user.id)
    if not user:
        return
    cart = await db.get_cart(user["id"])
    if not cart:
        await call.answer("Корзина пуста", show_alert=True)
        return
    total = sum(item["price"] * item["quantity"] for item in cart)
    if user["balance"] < total:
        await call.answer("Недостаточно средств на балансе", show_alert=True)
        return
    # Ensure stock available
    for item in cart:
        stock_items = await db.list_stock_items(item["product_id"], item["quantity"])
        if len(stock_items) < item["quantity"]:
            await call.answer("Товара недостаточно на складе", show_alert=True)
            return
    await db.adjust_balance(user["id"], -total)
    await db.clear_cart(user["id"])
    await deliver_order(call.message.bot, user["id"], call.from_user.id, cart, db)
    await edit_message_text(call.message, "Спасибо за покупку! Проверьте личные сообщения с товаром.")


async def buy_now(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    user = await db.get_user_by_tg_id(call.from_user.id)
    if not user:
        return
    product_id = int(call.data.split(":")[2])
    product = await db.get_product(product_id)
    if not product:
        await call.answer("Товар недоступен", show_alert=True)
        return
    stock_items = await db.pop_stock_items(product_id, 1)
    if len(stock_items) < 1:
        await call.answer("Товар закончился", show_alert=True)
        return
    price = product["price"]
    if user["balance"] < price:
        await call.answer("Недостаточно средств", show_alert=True)
        # return stock to DB
        for payload in stock_items:
            await db.add_stock_item(product_id, json.loads(payload["payload"]))
        return
    await db.adjust_balance(user["id"], -price)
    order_id = await db.create_order(user["id"], product_id, 1, price)
    for payload in stock_items:
        data = json.loads(payload["payload"])
        await db.add_delivered_item(order_id, data)
        await send_payload(call.bot, call.from_user.id, data)
    await call.bot.send_message(call.from_user.id, "Поздравляем с покупкой!")
    await call.message.edit_reply_markup()


async def deliver_order(bot: types.Bot, user_id: int, chat_id: int, cart: List[Dict[str, any]], db: Database) -> None:
    for item in cart:
        product_id = item["product_id"]
        quantity = item["quantity"]
        stock_payloads = await db.pop_stock_items(product_id, quantity)
        if len(stock_payloads) < quantity:
            await bot.send_message(chat_id, f"Товара {item['title']} недостаточно на складе. Средства возвращены.")
            await db.adjust_balance(user_id, item["price"] * quantity)
            continue
        total_price = item["price"] * quantity
        order_id = await db.create_order(user_id, product_id, quantity, total_price)
        for payload in stock_payloads:
            data = json.loads(payload["payload"])
            await db.add_delivered_item(order_id, data)
            await send_payload(bot, chat_id, data)
        await bot.send_message(chat_id, f"🎉 Покупка {item['title']} ({quantity} шт.) успешно завершена!")


async def handle_balance(message: types.Message) -> None:
    db = await get_db(message)
    user = await ensure_user(message)
    text = (
        f"<b>Ваш баланс:</b> {format_balance(user['balance'])} ₽\n\n"
        f"Для пополнения выберите способ или свяжитесь с оператором."
    )
    config = await get_config(message)
    buttons = types.InlineKeyboardMarkup(row_width=1)
    buttons.add(
        types.InlineKeyboardButton(text="Пополнить криптой", callback_data="topup:crypto"),
        types.InlineKeyboardButton(text="Пополнить картой", callback_data="topup:card"),
    )
    await message.answer(text, reply_markup=buttons)


async def handle_topup_instruction(call: types.CallbackQuery) -> None:
    await call.answer()
    config = await get_config(call)
    if call.data.endswith("crypto"):
        text = config.payment_instructions_crypto
    else:
        text = config.payment_instructions_card
    await call.message.answer(text)


async def handle_history(message: types.Message) -> None:
    db = await get_db(message)
    user = await ensure_user(message)
    orders = await db.list_orders_for_user(user["id"])
    if not orders:
        await message.answer("История покупок пуста.")
        return
    for order in orders[:10]:
        detail_text = (
            f"<b>{order.get('title') or 'Товар удалён'}</b>\n"
            f"Количество: {order['quantity']}\n"
            f"Сумма: {order['total_price']} ₽\n"
            f"Дата: {order['created_at']}"
        )
        await message.answer(detail_text, reply_markup=order_detail_keyboard(order["id"]))


async def order_items(call: types.CallbackQuery) -> None:
    await call.answer()
    db = await get_db(call)
    order_id = int(call.data.split(":")[2])
    items = await db.list_delivered_items(order_id)
    if not items:
        await call.message.answer("Данные о доставке отсутствуют.")
        return
    for payload in items:
        data = json.loads(payload["payload"])
        await send_payload(call.bot, call.from_user.id, data)


async def handle_support(message: types.Message) -> None:
    config = await get_config(message)
    if config.support_username:
        await message.answer(
            f"Свяжитесь с оператором: https://t.me/{config.support_username}",
            disable_web_page_preview=True,
        )
    else:
        await message.answer("Напишите оператору напрямую: ответьте на это сообщение.")


async def handle_request_product(message: types.Message) -> None:
    await handle_support(message)


async def back_to_menu(call: types.CallbackQuery) -> None:
    await call.answer()
    config = await get_config(call)
    menu = build_main_menu(call.from_user.id in config.admin_ids)
    await edit_message_text(call.message, "Главное меню", reply_markup=None)
    await call.message.answer("Вы вернулись в главное меню.", reply_markup=menu)


def register(dp: Dispatcher) -> None:
    dp.register_message_handler(cmd_start, CommandStart())
    dp.register_message_handler(show_categories, Text(equals="🛍 Категории"))
    dp.register_message_handler(handle_request_product, Text(equals="📩 Запросить товар"))
    dp.register_message_handler(handle_support, Text(equals="🆘 Поддержка"))
    dp.register_message_handler(handle_balance, Text(equals="💳 Баланс"))
    dp.register_message_handler(handle_history, Text(equals="🧾 История"))
    dp.register_message_handler(handle_cart_open, Text(equals="🧺 Корзина"))

    dp.register_callback_query_handler(categories_callback, lambda c: c.data.startswith("category:"))
    dp.register_callback_query_handler(show_product, lambda c: c.data.startswith("product:"))
    dp.register_callback_query_handler(back_to_categories, lambda c: c.data == "back:categories")
    dp.register_callback_query_handler(back_to_category, lambda c: c.data.startswith("back:category:"))
    dp.register_callback_query_handler(cart_add, lambda c: c.data.startswith("cart:add:"))
    dp.register_callback_query_handler(cart_remove_one, lambda c: c.data.startswith("cart:remove_one:"))
    dp.register_callback_query_handler(cart_remove_all, lambda c: c.data.startswith("cart:remove_all:"))
    dp.register_callback_query_handler(cart_clear, lambda c: c.data == "cart:clear")
    dp.register_callback_query_handler(process_checkout, lambda c: c.data == "cart:checkout")
    dp.register_callback_query_handler(handle_cart_open, lambda c: c.data == "cart:open")
    dp.register_callback_query_handler(buy_now, lambda c: c.data.startswith("buy:now:"))
    dp.register_callback_query_handler(back_to_menu, lambda c: c.data == "back:menu")
    dp.register_callback_query_handler(handle_topup_instruction, lambda c: c.data.startswith("topup:"))
    dp.register_callback_query_handler(order_items, lambda c: c.data.startswith("order:items:"))
