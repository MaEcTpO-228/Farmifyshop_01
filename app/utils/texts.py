from typing import Dict, List


def format_balance(balance: int) -> str:
    return f"{balance:,}".replace(",", " ")


def format_product(product: Dict[str, any], stock_count: int) -> str:
    description = product.get("description") or "Описание не указано"
    price = product.get("price", 0)
    lines = [
        f"<b>{product['title']}</b>",
        description,
        "",
        f"<b>Цена:</b> {price} ₽",
        f"<b>В наличии:</b> {stock_count} шт.",
    ]
    return "\n".join(lines)


def format_cart(items: List[Dict[str, any]]) -> str:
    if not items:
        return "Ваша корзина пуста."
    total = 0
    lines = ["<b>Корзина</b>"]
    for item in items:
        subtotal = item["price"] * item["quantity"]
        total += subtotal
        lines.append(
            f"\n<b>{item['title']}</b>\nКоличество: {item['quantity']} шт.\nЦена: {item['price']} ₽\nСумма: {subtotal} ₽"
        )
    lines.append("\n<b>Итого:</b> {} ₽".format(total))
    return "\n".join(lines)


def format_orders(orders: List[Dict[str, any]]) -> str:
    if not orders:
        return "История пуста."
    lines = ["<b>История покупок</b>"]
    for order in orders:
        title = order.get("title") or "Товар удалён"
        lines.append(
            f"\n<b>{title}</b>\nКоличество: {order['quantity']}\nСумма: {order['total_price']} ₽\nДата: {order['created_at']}"
        )
    return "\n".join(lines)
