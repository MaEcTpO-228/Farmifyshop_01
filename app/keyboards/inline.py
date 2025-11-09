from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def categories_keyboard(categories):
    markup = InlineKeyboardMarkup(row_width=2)
    for category in categories:
        markup.insert(
            InlineKeyboardButton(
                text=f"{category['title']} ({category['products_count']})",
                callback_data=f"category:{category['id']}",
            )
        )
    return markup


def products_keyboard(products, back_id: int):
    markup = InlineKeyboardMarkup(row_width=1)
    for product in products:
        stock_count = product.get("stock_count", 0)
        markup.add(
            InlineKeyboardButton(
                text=f"{product['title']} — {stock_count} шт.",
                callback_data=f"product:{product['id']}",
            )
        )
    markup.add(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"back:category:{back_id}"))
    return markup


def product_actions_keyboard(product_id: int, quantity_in_cart: int, can_buy: bool):
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton(
            text="➕ Добавить в корзину",
            callback_data=f"cart:add:{product_id}",
        ),
        InlineKeyboardButton(
            text="➖ Убрать",
            callback_data=f"cart:remove_one:{product_id}",
        ),
    )
    markup.add(
        InlineKeyboardButton(
            text="🧺 Открыть корзину",
            callback_data="cart:open",
        ),
    )
    if can_buy:
        markup.add(
            InlineKeyboardButton(
                text="💳 Купить сейчас",
                callback_data=f"buy:now:{product_id}",
            )
        )
    markup.add(
        InlineKeyboardButton(text="⬅️ Назад", callback_data="back:categories"),
    )
    return markup


def cart_keyboard(items):
    markup = InlineKeyboardMarkup(row_width=2)
    for item in items:
        product_id = item["product_id"]
        markup.row(
            InlineKeyboardButton(
                text=f"➕ {item['title']}", callback_data=f"cart:add:{product_id}"
            ),
            InlineKeyboardButton(
                text=f"➖ {item['title']}", callback_data=f"cart:remove_one:{product_id}"
            ),
        )
        markup.add(
            InlineKeyboardButton(
                text=f"❌ Удалить {item['title']}",
                callback_data=f"cart:remove_all:{product_id}",
            )
        )
    if items:
        markup.row(
            InlineKeyboardButton(text="🧹 Очистить корзину", callback_data="cart:clear"),
            InlineKeyboardButton(text="💳 Оформить заказ", callback_data="cart:checkout"),
        )
    markup.add(InlineKeyboardButton(text="⬅️ Назад", callback_data="back:menu"))
    return markup


def admin_categories_keyboard(categories):
    markup = InlineKeyboardMarkup(row_width=2)
    for category in categories:
        markup.insert(
            InlineKeyboardButton(
                text=f"{category['title']} ({category['products_count']})",
                callback_data=f"admin:category:{category['id']}",
            )
        )
    markup.add(InlineKeyboardButton(text="➕ Добавить категорию", callback_data="admin:category:add"))
    return markup


def admin_category_actions(category_id: int):
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton(text="✏️ Переименовать", callback_data=f"admin:category:rename:{category_id}"),
        InlineKeyboardButton(text="📝 Описание", callback_data=f"admin:category:desc:{category_id}"),
    )
    markup.add(
        InlineKeyboardButton(text="🖼 Обновить фото", callback_data=f"admin:category:photo:{category_id}"),
        InlineKeyboardButton(text="🗑 Удалить", callback_data=f"admin:category:delete:{category_id}"),
    )
    markup.add(
        InlineKeyboardButton(text="📦 Товары", callback_data=f"admin:category:products:{category_id}"),
        InlineKeyboardButton(text="⬅️ Назад", callback_data="admin:category:back"),
    )
    return markup


def admin_products_keyboard(category_id: int, products):
    markup = InlineKeyboardMarkup(row_width=1)
    for product in products:
        markup.add(
            InlineKeyboardButton(
                text=f"{product['title']} — {product['stock_count']} шт.",
                callback_data=f"admin:product:{product['id']}:{category_id}",
            )
        )
    markup.add(InlineKeyboardButton(text="➕ Новый товар", callback_data=f"admin:product:add:{category_id}"))
    markup.add(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin:category:{category_id}"))
    return markup


def admin_product_actions(product_id: int, category_id: int):
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton(text="➕ Добавить на склад", callback_data=f"admin:stock:add:{product_id}:{category_id}"),
        InlineKeyboardButton(text="📄 Склад", callback_data=f"admin:stock:view:{product_id}:{category_id}"),
    )
    markup.add(
        InlineKeyboardButton(text="✏️ Изменить", callback_data=f"admin:product:edit:{product_id}:{category_id}"),
        InlineKeyboardButton(text="🗑 Удалить", callback_data=f"admin:product:delete:{product_id}:{category_id}"),
    )
    markup.add(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin:product:back:{category_id}"))
    return markup


def admin_product_edit_keyboard(product_id: int, category_id: int):
    markup = InlineKeyboardMarkup(row_width=2)
    markup.add(
        InlineKeyboardButton(text="Название", callback_data=f"admin:product:edit:title:{product_id}:{category_id}"),
        InlineKeyboardButton(text="Описание", callback_data=f"admin:product:edit:description:{product_id}:{category_id}"),
    )
    markup.add(
        InlineKeyboardButton(text="Цена", callback_data=f"admin:product:edit:price:{product_id}:{category_id}"),
        InlineKeyboardButton(text="Фото", callback_data=f"admin:product:edit:photo:{product_id}:{category_id}"),
    )
    markup.add(InlineKeyboardButton(text="⬅️ Назад", callback_data=f"admin:product:{product_id}:{category_id}"))
    return markup


def admin_users_keyboard(users):
    markup = InlineKeyboardMarkup(row_width=1)
    for user in users:
        markup.add(
            InlineKeyboardButton(
                text=f"{user['full_name']} — {user['balance']} ₽",
                callback_data=f"admin:user:{user['tg_id']}",
            )
        )
    return markup


def order_detail_keyboard(order_id: int):
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton(text="📦 Полученные товары", callback_data=f"order:items:{order_id}"))
    return markup
