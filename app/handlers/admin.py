from __future__ import annotations

import json
from typing import Dict, List, Optional

from aiogram import Dispatcher, types
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters import Text

from app.config import Config
from app.database import Database
from app.keyboards.inline import (
    admin_categories_keyboard,
    admin_category_actions,
    admin_product_actions,
    admin_product_edit_keyboard,
    admin_products_keyboard,
    admin_users_keyboard,
)
from app.keyboards.main import build_main_menu
from app.utils.states import AdminStates
from app.utils.stock import serialize_message
from app.utils.texts import format_product


async def get_db(message_or_call) -> Database:
    return message_or_call.bot.get("db")


async def get_config(message_or_call) -> Config:
    return message_or_call.bot.get("config")


async def ensure_admin_message(message: types.Message) -> bool:
    config = await get_config(message)
    if message.from_user.id not in config.admin_ids:
        await message.answer("Недостаточно прав.")
        return False
    return True


async def ensure_admin_call(call: types.CallbackQuery) -> bool:
    config = await get_config(call)
    if call.from_user.id not in config.admin_ids:
        await call.answer("Недостаточно прав", show_alert=True)
        return False
    return True


async def admin_users_list(message: types.Message) -> None:
    if not await ensure_admin_message(message):
        return
    db = await get_db(message)
    users = await db.list_users()
    if not users:
        await message.answer("Пользователей пока нет.")
        return
    lines = ["<b>Пользователи</b>"]
    for user in users[:15]:
        mention = user.get("username") and f"@{user['username']}" or user["full_name"]
        lines.append(f"{mention} — баланс {user['balance']} ₽")
    if len(users) > 15:
        lines.append(f"… всего {len(users)} пользователей")
    await message.answer("\n".join(lines), reply_markup=admin_users_keyboard(users[:25]))


async def admin_balance(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        return
    await state.set_state(AdminStates.waiting_for_balance_target.state)
    await message.answer("Отправьте ID пользователя или его @username для пополнения.")


async def process_balance_target(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    target = message.text.strip()
    db = await get_db(message)
    user: Optional[Dict[str, any]] = None
    if target.isdigit():
        user = await db.get_user_by_tg_id(int(target))
    elif target.startswith("@"):
        user = await db.get_user_by_username(target[1:])
    if not user:
        await message.answer("Пользователь не найден. Попробуйте снова.")
        return
    await state.update_data(target_user=user)
    await state.set_state(AdminStates.waiting_for_balance_amount.state)
    await message.answer(
        f"Текущий баланс {user['full_name']}: {user['balance']} ₽.\n"
        "Отправьте сумму для пополнения (можно отрицательную)."
    )


async def process_balance_amount(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    try:
        amount = int(message.text.strip())
    except ValueError:
        await message.answer("Введите целое число.")
        return
    data = await state.get_data()
    user = data.get("target_user")
    if not user:
        await message.answer("Сессия устарела.")
        await state.finish()
        return
    db = await get_db(message)
    await db.adjust_balance(user["id"], amount)
    updated = await db.get_user_by_id(user["id"])
    await message.answer(
        f"Баланс пользователя {updated['full_name']} теперь {updated['balance']} ₽.",
        reply_markup=build_main_menu(True),
    )
    await state.finish()


async def admin_categories_menu(message: types.Message) -> None:
    if not await ensure_admin_message(message):
        return
    db = await get_db(message)
    categories = await db.list_categories()
    if not categories:
        await message.answer("Категорий пока нет. Используйте кнопку ниже, чтобы создать первую.")
    await message.answer("Управление категориями:", reply_markup=admin_categories_keyboard(categories))


async def admin_products_menu(message: types.Message) -> None:
    if not await ensure_admin_message(message):
        return
    db = await get_db(message)
    categories = await db.list_categories()
    if not categories:
        await message.answer("Сначала создайте категорию.")
        return
    await message.answer(
        "Выберите категорию для управления товарами:",
        reply_markup=admin_categories_keyboard(categories),
    )


async def admin_category_callback(call: types.CallbackQuery, state: FSMContext) -> None:
    if not await ensure_admin_call(call):
        return
    db = await get_db(call)
    parts = call.data.split(":")
    if len(parts) < 3:
        return
    action = parts[2]
    if len(parts) == 3 and parts[2].isdigit():
        category_id = int(parts[2])
        category = await db.get_category(category_id)
        if not category:
            await call.answer("Категория удалена", show_alert=True)
            return
        await call.message.edit_text(
            f"Категория <b>{category['title']}</b>",
            reply_markup=admin_category_actions(category_id),
        )
        await call.answer()
        return
    if action == "add":
        await state.set_state(AdminStates.waiting_for_new_category_title.state)
        await call.message.answer("Отправьте название новой категории.")
        await call.answer()
        return
    if action == "back":
        categories = await db.list_categories()
        await call.message.edit_text(
            "Управление категориями:",
            reply_markup=admin_categories_keyboard(categories),
        )
        await call.answer()
        return
    category_id = int(parts[3]) if len(parts) > 3 else None
    if action == "rename" and category_id:
        await state.set_state(AdminStates.waiting_for_category_new_title.state)
        await state.update_data(category_id=category_id)
        await call.message.answer("Отправьте новое название категории.")
        await call.answer()
        return
    if action == "desc" and category_id:
        await state.set_state(AdminStates.waiting_for_category_description_edit.state)
        await state.update_data(category_id=category_id)
        await call.message.answer("Отправьте новое описание категории.")
        await call.answer()
        return
    if action == "photo" and category_id:
        await state.set_state(AdminStates.waiting_for_category_photo.state)
        await state.update_data(category_id=category_id)
        await call.message.answer("Отправьте новое фото категории или текст 'удалить'.")
        await call.answer()
        return
    if action == "delete" and category_id:
        await db.delete_category(category_id)
        await call.answer("Категория удалена", show_alert=True)
        categories = await db.list_categories()
        await call.message.edit_text(
            "Управление категориями:",
            reply_markup=admin_categories_keyboard(categories),
        )
        return
    if action == "products" and category_id:
        await show_admin_products(call, category_id)
        return


async def show_admin_products(call: types.CallbackQuery, category_id: int) -> None:
    db = await get_db(call)
    products = await db.list_products_by_category(category_id)
    await call.message.edit_text(
        "Выберите товар:",
        reply_markup=admin_products_keyboard(category_id, products),
    )
    await call.answer()


async def handle_new_category_title(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    title = message.text.strip()
    if not title:
        await message.answer("Название не может быть пустым.")
        return
    await state.update_data(new_category_title=title)
    await state.set_state(AdminStates.waiting_for_new_category_description.state)
    await message.answer("Отправьте описание категории или '-' чтобы пропустить.")


async def handle_new_category_description(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    description = message.text if message.text != "-" else ""
    await state.update_data(new_category_description=description)
    await state.set_state(AdminStates.waiting_for_category_photo.state)
    await message.answer("Отправьте фото категории или '-' для пропуска.")


async def handle_new_category_photo(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    data = await state.get_data()
    if data.get("new_category_title") is not None:
        title = data.get("new_category_title")
        description = data.get("new_category_description", "")
        if message.photo:
            photo_id = message.photo[-1].file_id
        elif message.text and message.text.strip() == "-":
            photo_id = None
        else:
            await message.answer("Пожалуйста отправьте фото или '-' для пропуска.")
            return
        db = await get_db(message)
        await db.create_category(title, description, photo_id)
        await message.answer("Категория создана.", reply_markup=build_main_menu(True))
        await state.finish()
        return
    category_id = data.get("category_id")
    if not category_id:
        await message.answer("Сессия устарела.")
        await state.finish()
        return
    if message.photo:
        photo_id = message.photo[-1].file_id
    elif message.text and message.text.lower().strip() in {"-", "удалить"}:
        photo_id = None
    else:
        await message.answer("Отправьте фото или текст 'удалить'.")
        return
    db = await get_db(message)
    await db.update_category_photo(category_id, photo_id)
    await message.answer("Фото категории обновлено.")
    await state.finish()


async def handle_category_rename(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    new_title = message.text.strip()
    data = await state.get_data()
    category_id = data.get("category_id")
    if not category_id:
        await message.answer("Сессия устарела.")
        await state.finish()
        return
    db = await get_db(message)
    await db.rename_category(category_id, new_title)
    await message.answer("Название категории обновлено.")
    await state.finish()


async def handle_category_description_edit(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    description = message.text.strip()
    data = await state.get_data()
    category_id = data.get("category_id")
    db = await get_db(message)
    await db.update_category_description(category_id, description)
    await message.answer("Описание обновлено.")
    await state.finish()


async def admin_product_callback(call: types.CallbackQuery, state: FSMContext) -> None:
    if not await ensure_admin_call(call):
        return
    db = await get_db(call)
    parts = call.data.split(":")
    if len(parts) < 3:
        return
    if len(parts) == 4 and parts[2].isdigit():
        product_id = int(parts[2])
        category_id = int(parts[3])
        product = await db.get_product(product_id)
        if not product:
            await call.answer("Товар удалён", show_alert=True)
            return
        stock_count = await db.count_product_stock(product_id)
        text = format_product(product, stock_count)
        if product.get("photo_file_id"):
            await call.message.edit_media(
                types.InputMediaPhoto(product["photo_file_id"], caption=text),
                reply_markup=admin_product_actions(product_id, category_id),
            )
        else:
            await call.message.edit_text(
                text,
                reply_markup=admin_product_actions(product_id, category_id),
            )
        await call.answer()
        return
    action = parts[2]
    if action == "add" and len(parts) >= 4:
        category_id = int(parts[3])
        await state.set_state(AdminStates.waiting_for_product_title.state)
        await state.update_data(category_id=category_id)
        await call.message.answer("Введите название товара.")
        await call.answer()
        return
    if action == "back" and len(parts) >= 4:
        category_id = int(parts[3])
        await show_admin_products(call, category_id)
        return
    if action == "delete" and len(parts) >= 5:
        product_id = int(parts[3])
        category_id = int(parts[4])
        await db.delete_product(product_id)
        await call.answer("Товар удалён", show_alert=True)
        await show_admin_products(call, category_id)
        return
    if action == "edit" and len(parts) == 5:
        product_id = int(parts[3])
        category_id = int(parts[4])
        await call.message.edit_text(
            "Что изменить?",
            reply_markup=admin_product_edit_keyboard(product_id, category_id),
        )
        await call.answer()
        return
    if action == "edit" and len(parts) >= 6:
        field = parts[3]
        product_id = int(parts[4])
        category_id = int(parts[5])
        await state.set_state(AdminStates.waiting_for_product_new_value.state)
        await state.update_data(product_id=product_id, field=field, category_id=category_id)
        if field == "photo":
            await call.message.answer("Отправьте новое фото товара или '-' для удаления.")
        elif field == "price":
            await call.message.answer("Введите новую цену (число).")
        else:
            await call.message.answer("Введите новое значение.")
        await call.answer()
        return


async def admin_stock_callback(call: types.CallbackQuery, state: FSMContext) -> None:
    if not await ensure_admin_call(call):
        return
    db = await get_db(call)
    parts = call.data.split(":")
    if len(parts) < 4:
        return
    action = parts[2]
    product_id = int(parts[3])
    category_id = int(parts[4]) if len(parts) > 4 else None
    if action == "add":
        await state.set_state(AdminStates.waiting_for_stock_messages.state)
        await state.update_data(product_id=product_id, category_id=category_id, uploaded=0)
        await call.message.answer(
            "Отправляйте сообщения с товарами. Каждое сообщение добавится как отдельная позиция.\n"
            "Когда закончите, отправьте команду /done."
        )
        await call.answer()
        return
    if action == "view":
        stock_items = await db.list_stock_items(product_id, limit=10)
        total = await db.count_product_stock(product_id)
        if not stock_items:
            await call.answer("Склад пуст", show_alert=True)
        else:
            await call.answer()
            await call.message.answer(
                f"На складе {total} шт. (показаны первые {len(stock_items)})."
            )
        return


async def handle_new_product_title(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    title = message.text.strip()
    if not title:
        await message.answer("Название не может быть пустым.")
        return
    await state.update_data(product_title=title)
    await state.set_state(AdminStates.waiting_for_product_description.state)
    await message.answer("Введите описание товара.")


async def handle_new_product_description(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    await state.update_data(product_description=message.text or "")
    await state.set_state(AdminStates.waiting_for_product_price.state)
    await message.answer("Введите цену товара (число).")


async def handle_new_product_price(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    try:
        price = int(message.text.strip())
    except ValueError:
        await message.answer("Введите целое число для цены.")
        return
    await state.update_data(product_price=price)
    await state.set_state(AdminStates.waiting_for_product_photo.state)
    await message.answer("Отправьте фото товара или '-' для пропуска.")


async def handle_new_product_photo(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    data = await state.get_data()
    category_id = data.get("category_id")
    if not category_id:
        await message.answer("Сессия устарела.")
        await state.finish()
        return
    photo_id = None
    if message.photo:
        photo_id = message.photo[-1].file_id
    elif message.text and message.text.strip() == "-":
        photo_id = None
    else:
        await message.answer("Отправьте фото или '-' для пропуска.")
        return
    db = await get_db(message)
    product_id = await db.create_product(
        category_id,
        data.get("product_title"),
        data.get("product_description", ""),
        data.get("product_price", 0),
        photo_id,
    )
    await message.answer("Товар создан. Добавьте позиции на склад через меню.")
    await state.finish()


async def handle_product_edit(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    data = await state.get_data()
    product_id = data.get("product_id")
    field = data.get("field")
    category_id = data.get("category_id")
    if not product_id or not field:
        await message.answer("Сессия устарела.")
        await state.finish()
        return
    db = await get_db(message)
    if field == "photo":
        if message.photo:
            await db.update_product(product_id, photo_file_id=message.photo[-1].file_id)
        elif message.text and message.text.strip() in {"-", "удалить"}:
            await db.update_product(product_id, photo_file_id=None)
        else:
            await message.answer("Отправьте фото или '-' для удаления.")
            return
    elif field == "price":
        try:
            price = int(message.text.strip())
        except ValueError:
            await message.answer("Введите число для цены.")
            return
        await db.update_product(product_id, price=price)
    elif field == "title":
        await db.update_product(product_id, title=message.text.strip())
    elif field == "description":
        await db.update_product(product_id, description=message.text.strip())
    await message.answer("Товар обновлён.")
    await state.finish()


async def handle_stock_message(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    if message.text and message.text.startswith("/done"):
        return
    data = await state.get_data()
    product_id = data.get("product_id")
    if not product_id:
        await message.answer("Сессия устарела.")
        await state.finish()
        return
    payload = serialize_message(message)
    if not payload:
        await message.answer("Не удалось сохранить этот тип сообщения. Попробуйте другой формат.")
        return
    db = await get_db(message)
    await db.add_stock_item(product_id, payload)
    uploaded = data.get("uploaded", 0) + 1
    await state.update_data(uploaded=uploaded)
    await message.answer(f"Добавлено позиций: {uploaded}")


async def finish_stock_upload(message: types.Message, state: FSMContext) -> None:
    if not await ensure_admin_message(message):
        await state.finish()
        return
    data = await state.get_data()
    uploaded = data.get("uploaded", 0)
    category_id = data.get("category_id")
    await message.answer(f"Загрузка завершена. Добавлено {uploaded} единиц товара.")
    await state.finish()
    if category_id:
        db = await get_db(message)
        products = await db.list_products_by_category(category_id)
        await message.answer(
            "Обновлённый список товаров:",
            reply_markup=admin_products_keyboard(category_id, products),
        )


async def admin_user_detail(call: types.CallbackQuery) -> None:
    if not await ensure_admin_call(call):
        return
    db = await get_db(call)
    tg_id = int(call.data.split(":")[2])
    user = await db.get_user_by_tg_id(tg_id)
    if not user:
        await call.answer("Пользователь не найден", show_alert=True)
        return
    orders = await db.list_orders_for_user(user["id"])
    total_spent = sum(order["total_price"] for order in orders)
    text = (
        f"<b>{user['full_name']}</b>\n"
        f"ID: {user['tg_id']}\n"
        f"Баланс: {user['balance']} ₽\n"
        f"Покупок: {len(orders)}, сумма {total_spent} ₽"
    )
    await call.message.answer(text)
    await call.answer()


def register(dp: Dispatcher) -> None:
    dp.register_message_handler(admin_users_list, Text(equals="👥 Пользователи"), state="*")
    dp.register_message_handler(admin_balance, Text(equals="💼 Баланс админа"), state="*")
    dp.register_message_handler(admin_categories_menu, Text(equals="🗂 Категории"), state="*")
    dp.register_message_handler(admin_products_menu, Text(equals="📦 Товары"), state="*")

    dp.register_message_handler(handle_new_category_title, state=AdminStates.waiting_for_new_category_title)
    dp.register_message_handler(handle_new_category_description, state=AdminStates.waiting_for_new_category_description)
    dp.register_message_handler(handle_new_category_photo, content_types=types.ContentType.ANY, state=AdminStates.waiting_for_category_photo)

    dp.register_message_handler(handle_category_rename, state=AdminStates.waiting_for_category_new_title)
    dp.register_message_handler(handle_category_description_edit, state=AdminStates.waiting_for_category_description_edit)
    dp.register_message_handler(process_balance_target, state=AdminStates.waiting_for_balance_target)
    dp.register_message_handler(process_balance_amount, state=AdminStates.waiting_for_balance_amount)

    dp.register_message_handler(handle_new_product_title, state=AdminStates.waiting_for_product_title)
    dp.register_message_handler(handle_new_product_description, state=AdminStates.waiting_for_product_description)
    dp.register_message_handler(handle_new_product_price, state=AdminStates.waiting_for_product_price)
    dp.register_message_handler(handle_new_product_photo, content_types=types.ContentType.ANY, state=AdminStates.waiting_for_product_photo)

    dp.register_message_handler(handle_product_edit, content_types=types.ContentType.ANY, state=AdminStates.waiting_for_product_new_value)

    dp.register_message_handler(finish_stock_upload, commands=["done"], state=AdminStates.waiting_for_stock_messages)
    dp.register_message_handler(handle_stock_message, content_types=types.ContentType.ANY, state=AdminStates.waiting_for_stock_messages)

    dp.register_callback_query_handler(admin_category_callback, lambda c: c.data.startswith("admin:category:"), state="*")
    dp.register_callback_query_handler(admin_product_callback, lambda c: c.data.startswith("admin:product:"), state="*")
    dp.register_callback_query_handler(admin_stock_callback, lambda c: c.data.startswith("admin:stock:"), state="*")
    dp.register_callback_query_handler(admin_user_detail, lambda c: c.data.startswith("admin:user:"), state="*")
