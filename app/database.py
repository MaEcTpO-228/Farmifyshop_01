from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import aiosqlite


class Database:
    def __init__(self, path: str) -> None:
        self._path = path
        Path(os.path.dirname(path) or ".").mkdir(parents=True, exist_ok=True)
        self._pool: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        if self._pool is None:
            self._pool = await aiosqlite.connect(self._path)
            self._pool.row_factory = aiosqlite.Row
            await self._pool.execute("PRAGMA foreign_keys = ON;")

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def setup(self) -> None:
        await self.connect()
        assert self._pool is not None
        await self._pool.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tg_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                full_name TEXT,
                balance INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                photo_file_id TEXT
            );

            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                price INTEGER NOT NULL DEFAULT 0,
                photo_file_id TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS stock_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS cart_items (
                user_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                PRIMARY KEY (user_id, product_id),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                total_price INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS delivered_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                payload TEXT NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
            );
            """
        )
        await self._pool.commit()

    async def _fetchone(self, query: str, params: Sequence[Any] = ()) -> Optional[aiosqlite.Row]:
        assert self._pool is not None
        async with self._pool.execute(query, params) as cursor:
            return await cursor.fetchone()

    async def _fetchall(self, query: str, params: Sequence[Any] = ()) -> List[aiosqlite.Row]:
        assert self._pool is not None
        async with self._pool.execute(query, params) as cursor:
            rows = await cursor.fetchall()
        return list(rows)

    async def _execute(self, query: str, params: Sequence[Any] = ()) -> None:
        assert self._pool is not None
        await self._pool.execute(query, params)
        await self._pool.commit()

    async def upsert_user(self, tg_id: int, username: Optional[str], full_name: str) -> Dict[str, Any]:
        await self.connect()
        assert self._pool is not None
        now = datetime.utcnow().isoformat()
        await self._pool.execute(
            """
            INSERT INTO users (tg_id, username, full_name, balance, created_at)
            VALUES (?, ?, ?, 0, ?)
            ON CONFLICT(tg_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name
            """,
            (tg_id, username, full_name, now),
        )
        await self._pool.commit()
        return await self.get_user_by_tg_id(tg_id)

    async def get_user_by_tg_id(self, tg_id: int) -> Optional[Dict[str, Any]]:
        row = await self._fetchone("SELECT * FROM users WHERE tg_id = ?", (tg_id,))
        return dict(row) if row else None

    async def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        row = await self._fetchone(
            "SELECT * FROM users WHERE LOWER(username) = LOWER(?)",
            (username,),
        )
        return dict(row) if row else None

    async def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        row = await self._fetchone("SELECT * FROM users WHERE id = ?", (user_id,))
        return dict(row) if row else None

    async def list_users(self) -> List[Dict[str, Any]]:
        rows = await self._fetchall("SELECT * FROM users ORDER BY created_at DESC")
        return [dict(row) for row in rows]

    async def adjust_balance(self, user_id: int, delta: int) -> None:
        await self._execute("UPDATE users SET balance = balance + ? WHERE id = ?", (delta, user_id))

    async def set_balance(self, user_id: int, value: int) -> None:
        await self._execute("UPDATE users SET balance = ? WHERE id = ?", (value, user_id))

    async def list_categories(self) -> List[Dict[str, Any]]:
        rows = await self._fetchall(
            """
            SELECT c.*, (
                SELECT COUNT(*) FROM products p WHERE p.category_id = c.id
            ) AS products_count
            FROM categories c
            ORDER BY c.id
            """
        )
        return [dict(row) for row in rows]

    async def create_category(self, title: str, description: str = "", photo_file_id: Optional[str] = None) -> int:
        now = datetime.utcnow().isoformat()
        assert self._pool is not None
        cursor = await self._pool.execute(
            "INSERT INTO categories (title, description, photo_file_id) VALUES (?, ?, ?)",
            (title, description, photo_file_id),
        )
        await self._pool.commit()
        return cursor.lastrowid

    async def delete_category(self, category_id: int) -> None:
        await self._execute("DELETE FROM categories WHERE id = ?", (category_id,))

    async def rename_category(self, category_id: int, new_title: str) -> None:
        await self._execute("UPDATE categories SET title = ? WHERE id = ?", (new_title, category_id))

    async def update_category_description(self, category_id: int, description: str) -> None:
        await self._execute("UPDATE categories SET description = ? WHERE id = ?", (description, category_id))

    async def update_category_photo(self, category_id: int, photo_file_id: Optional[str]) -> None:
        await self._execute("UPDATE categories SET photo_file_id = ? WHERE id = ?", (photo_file_id, category_id))

    async def get_category(self, category_id: int) -> Optional[Dict[str, Any]]:
        row = await self._fetchone("SELECT * FROM categories WHERE id = ?", (category_id,))
        return dict(row) if row else None

    async def create_product(
        self,
        category_id: int,
        title: str,
        description: str,
        price: int,
        photo_file_id: Optional[str],
    ) -> int:
        assert self._pool is not None
        now = datetime.utcnow().isoformat()
        cursor = await self._pool.execute(
            """
            INSERT INTO products (category_id, title, description, price, photo_file_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (category_id, title, description, price, photo_file_id, now),
        )
        await self._pool.commit()
        return cursor.lastrowid

    async def update_product(self, product_id: int, **fields: Any) -> None:
        if not fields:
            return
        columns = ", ".join(f"{key} = ?" for key in fields)
        params = list(fields.values()) + [product_id]
        await self._execute(f"UPDATE products SET {columns} WHERE id = ?", params)

    async def delete_product(self, product_id: int) -> None:
        await self._execute("DELETE FROM products WHERE id = ?", (product_id,))

    async def get_product(self, product_id: int) -> Optional[Dict[str, Any]]:
        row = await self._fetchone("SELECT * FROM products WHERE id = ?", (product_id,))
        return dict(row) if row else None

    async def list_products_by_category(self, category_id: int) -> List[Dict[str, Any]]:
        rows = await self._fetchall(
            """
            SELECT p.*, (
                SELECT COUNT(*) FROM stock_items s WHERE s.product_id = p.id
            ) AS stock_count
            FROM products p
            WHERE p.category_id = ?
            ORDER BY p.id
            """,
            (category_id,),
        )
        return [dict(row) for row in rows]

    async def count_product_stock(self, product_id: int) -> int:
        row = await self._fetchone(
            "SELECT COUNT(*) AS cnt FROM stock_items WHERE product_id = ?",
            (product_id,),
        )
        return int(row["cnt"]) if row else 0

    async def add_stock_item(self, product_id: int, payload: Dict[str, Any]) -> int:
        assert self._pool is not None
        now = datetime.utcnow().isoformat()
        cursor = await self._pool.execute(
            "INSERT INTO stock_items (product_id, payload, created_at) VALUES (?, ?, ?)",
            (product_id, json.dumps(payload), now),
        )
        await self._pool.commit()
        return cursor.lastrowid

    async def list_stock_items(self, product_id: int, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        query = "SELECT * FROM stock_items WHERE product_id = ? ORDER BY id"
        params: List[Any] = [product_id]
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)
        rows = await self._fetchall(query, params)
        return [dict(row) for row in rows]

    async def pop_stock_items(self, product_id: int, quantity: int) -> List[Dict[str, Any]]:
        assert self._pool is not None
        async with self._pool.execute("SELECT id, payload FROM stock_items WHERE product_id = ? ORDER BY id LIMIT ?", (product_id, quantity)) as cursor:
            rows = await cursor.fetchall()
        ids = [row["id"] for row in rows]
        if len(ids) < quantity:
            return []
        await self._pool.execute(
            f"DELETE FROM stock_items WHERE id IN ({','.join('?' for _ in ids)})",
            ids,
        )
        await self._pool.commit()
        return [dict(row) for row in rows]

    async def add_to_cart(self, user_id: int, product_id: int, delta: int) -> None:
        assert self._pool is not None
        row = await self._fetchone(
            "SELECT quantity FROM cart_items WHERE user_id = ? AND product_id = ?",
            (user_id, product_id),
        )
        if row:
            new_quantity = max(row["quantity"] + delta, 0)
            if new_quantity <= 0:
                await self._execute(
                    "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?",
                    (user_id, product_id),
                )
            else:
                await self._execute(
                    "UPDATE cart_items SET quantity = ? WHERE user_id = ? AND product_id = ?",
                    (new_quantity, user_id, product_id),
                )
        elif delta > 0:
            await self._execute(
                "INSERT INTO cart_items (user_id, product_id, quantity) VALUES (?, ?, ?)",
                (user_id, product_id, delta),
            )

    async def clear_cart(self, user_id: int) -> None:
        await self._execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))

    async def remove_product_from_cart(self, user_id: int, product_id: int) -> None:
        await self._execute(
            "DELETE FROM cart_items WHERE user_id = ? AND product_id = ?",
            (user_id, product_id),
        )

    async def get_cart(self, user_id: int) -> List[Dict[str, Any]]:
        rows = await self._fetchall(
            """
            SELECT ci.product_id, ci.quantity, p.title, p.price,
                (
                    SELECT COUNT(*) FROM stock_items s WHERE s.product_id = ci.product_id
                ) AS stock_count
            FROM cart_items ci
            JOIN products p ON p.id = ci.product_id
            WHERE ci.user_id = ?
            ORDER BY p.title
            """,
            (user_id,),
        )
        return [dict(row) for row in rows]

    async def get_cart_item(self, user_id: int, product_id: int) -> Optional[Dict[str, Any]]:
        row = await self._fetchone(
            "SELECT * FROM cart_items WHERE user_id = ? AND product_id = ?",
            (user_id, product_id),
        )
        return dict(row) if row else None

    async def product_reserved_quantity(self, product_id: int) -> int:
        row = await self._fetchone(
            "SELECT COALESCE(SUM(quantity), 0) AS total FROM cart_items WHERE product_id = ?",
            (product_id,),
        )
        return int(row["total"]) if row else 0

    async def create_order(self, user_id: int, product_id: int, quantity: int, total_price: int) -> int:
        assert self._pool is not None
        now = datetime.utcnow().isoformat()
        cursor = await self._pool.execute(
            """
            INSERT INTO orders (user_id, product_id, quantity, total_price, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, product_id, quantity, total_price, now),
        )
        await self._pool.commit()
        return cursor.lastrowid

    async def add_delivered_item(self, order_id: int, payload: Dict[str, Any]) -> None:
        await self._execute(
            "INSERT INTO delivered_items (order_id, payload) VALUES (?, ?)",
            (order_id, json.dumps(payload)),
        )

    async def list_orders_for_user(self, user_id: int) -> List[Dict[str, Any]]:
        rows = await self._fetchall(
            """
            SELECT o.*, p.title FROM orders o
            LEFT JOIN products p ON p.id = o.product_id
            WHERE o.user_id = ?
            ORDER BY o.created_at DESC
            """,
            (user_id,),
        )
        return [dict(row) for row in rows]

    async def list_delivered_items(self, order_id: int) -> List[Dict[str, Any]]:
        rows = await self._fetchall(
            "SELECT * FROM delivered_items WHERE order_id = ? ORDER BY id",
            (order_id,),
        )
        return [dict(row) for row in rows]

    async def has_category(self) -> bool:
        row = await self._fetchone("SELECT 1 FROM categories LIMIT 1")
        return bool(row)

    async def get_user_count(self) -> int:
        row = await self._fetchone("SELECT COUNT(*) AS total FROM users")
        return int(row["total"]) if row else 0
