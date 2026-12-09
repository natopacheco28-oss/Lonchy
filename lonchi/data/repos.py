"""Repositorios: único lugar con SQL. Devuelven sqlite3.Row o ids."""

from __future__ import annotations

import sqlite3
from typing import Any, Iterable, Sequence

from lonchi.data.db import Database


class BaseRepo:
    def __init__(self, db: Database):
        self.db = db


# --------------------------------------------------------------------------
# Configuración
# --------------------------------------------------------------------------


class SettingsRepo(BaseRepo):
    def get(self, key: str, default: str = "") -> str:
        with self.db.read() as connection:
            row = connection.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return default if row is None else str(row["value"])

    def set(self, key: str, value: str) -> None:
        with self.db.tx() as connection:
            connection.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value)),
            )

    def all(self) -> dict[str, str]:
        with self.db.read() as connection:
            rows = connection.execute("SELECT key, value FROM settings").fetchall()
        return {row["key"]: row["value"] for row in rows}


# --------------------------------------------------------------------------
# Platillos, paquetes y menú del día
# --------------------------------------------------------------------------


class ProductRepo(BaseRepo):
    def list(self, category: str | None = None, search: str | None = None, only_active: bool = True) -> list[sqlite3.Row]:
        clauses: list[str] = []
        params: list[Any] = []
        if only_active:
            clauses.append("active=1")
        if category and category != "Todos":
            clauses.append("category=?")
            params.append(category)
        if search:
            clauses.append("name LIKE ?")
            params.append(f"%{search.strip()}%")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.db.read() as connection:
            return connection.execute(
                f"SELECT * FROM products{where} ORDER BY sold_out, category, name", tuple(params)
            ).fetchall()

    def get(self, product_id: int) -> sqlite3.Row:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if row is None:
            raise KeyError(f"No existe el platillo {product_id}")
        return row

    def create(
        self,
        name: str,
        category: str,
        price_cents: int,
        photo_path: str | None = None,
        is_package: bool = False,
        sku: str | None = None,
    ) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO products(name, category, price_cents, photo_path, is_package, sku) VALUES(?,?,?,?,?,?)",
                (name, category, price_cents, photo_path, 1 if is_package else 0, sku),
            )
            return int(cursor.lastrowid)

    def update(self, product_id: int, **fields: Any) -> None:
        allowed = {"name", "category", "price_cents", "active", "sold_out", "is_package", "photo_path", "sku"}
        data = {key: value for key, value in fields.items() if key in allowed}
        if not data:
            return
        assignments = ", ".join(f"{key}=?" for key in data)
        with self.db.tx() as connection:
            connection.execute(
                f"UPDATE products SET {assignments} WHERE id=?", (*data.values(), product_id)
            )

    def set_sold_out(self, product_id: int, sold_out: bool) -> None:
        self.update(product_id, sold_out=1 if sold_out else 0)

    def delete(self, product_id: int) -> None:
        with self.db.tx() as connection:
            connection.execute("DELETE FROM products WHERE id=?", (product_id,))

    def used_in_orders(self, product_id: int) -> bool:
        count = self.db.scalar("SELECT COUNT(*) FROM order_items WHERE product_id=?", (product_id,))
        return bool(count)

    def categories(self) -> list[str]:
        with self.db.read() as connection:
            rows = connection.execute(
                "SELECT DISTINCT category FROM products WHERE active=1 ORDER BY category"
            ).fetchall()
        return [row["category"] for row in rows]

    def components(self, package_id: int) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM package_items WHERE package_id=? ORDER BY id", (package_id,)
            ).fetchall()

    def replace_components(self, package_id: int, components: Sequence[tuple[str, int, int | None]]) -> None:
        with self.db.tx() as connection:
            connection.execute("DELETE FROM package_items WHERE package_id=?", (package_id,))
            connection.executemany(
                "INSERT INTO package_items(package_id, name, qty, product_id) VALUES(?,?,?,?)",
                [(package_id, name, int(qty), product_id) for name, qty, product_id in components],
            )

    def daily_menu(self, menu_date: str) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT m.*, p.name, p.category, p.sold_out FROM daily_menu m "
                "JOIN products p ON p.id=m.product_id "
                "WHERE m.menu_date=? ORDER BY p.category, p.name",
                (menu_date,),
            ).fetchall()

    def upsert_daily_menu(self, menu_date: str, product_id: int, price_cents: int, available: bool = True) -> None:
        with self.db.tx() as connection:
            connection.execute(
                "INSERT INTO daily_menu(menu_date, product_id, price_cents, available) VALUES(?,?,?,?) "
                "ON CONFLICT(menu_date, product_id) DO UPDATE SET "
                "price_cents=excluded.price_cents, available=excluded.available",
                (menu_date, product_id, price_cents, 1 if available else 0),
            )

    def remove_daily_menu(self, menu_date: str, product_id: int) -> None:
        with self.db.tx() as connection:
            connection.execute("DELETE FROM daily_menu WHERE menu_date=? AND product_id=?", (menu_date, product_id))

    def daily_menu_price(self, product_id: int, menu_date: str) -> int | None:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT price_cents FROM daily_menu WHERE menu_date=? AND product_id=? AND available=1",
                (menu_date, product_id),
            ).fetchone()
        return None if row is None else int(row["price_cents"])


# --------------------------------------------------------------------------
# Mesas
# --------------------------------------------------------------------------


class TableRepo(BaseRepo):
    def list(self) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT t.*, o.id AS order_id, "
                "(SELECT COALESCE(SUM(i.qty*i.unit_price_cents),0) FROM order_items i WHERE i.order_id=o.id) AS total_cents "
                "FROM dining_tables t "
                "LEFT JOIN orders o ON o.table_id=t.id AND o.status='abierta' "
                "ORDER BY t.id"
            ).fetchall()

    def get(self, table_id: int) -> sqlite3.Row:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM dining_tables WHERE id=?", (table_id,)).fetchone()
        if row is None:
            raise KeyError(f"No existe la mesa {table_id}")
        return row

    def create(self, name: str, area: str | None = None) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute("INSERT INTO dining_tables(name, area) VALUES(?,?)", (name, area))
            return int(cursor.lastrowid)

    def rename(self, table_id: int, name: str, area: str | None = None) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE dining_tables SET name=?, area=? WHERE id=?", (name, area, table_id))

    def set_status(self, table_id: int, status: str) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE dining_tables SET status=? WHERE id=?", (status, table_id))

    def delete(self, table_id: int) -> None:
        with self.db.tx() as connection:
            connection.execute("DELETE FROM dining_tables WHERE id=?", (table_id,))


# --------------------------------------------------------------------------
# Pedidos y cuentas
# --------------------------------------------------------------------------


class OrderRepo(BaseRepo):
    def create(
        self,
        kind: str,
        table_id: int | None = None,
        customer_name: str | None = None,
        address: str | None = None,
        phone: str | None = None,
        notes: str | None = None,
        staff_id: int | None = None,
    ) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO orders(kind, table_id, customer_name, address, phone, notes, opened_by) "
                "VALUES(?,?,?,?,?,?,?)",
                (kind, table_id, customer_name, address, phone, notes, staff_id),
            )
            order_id = int(cursor.lastrowid)
            if table_id:
                connection.execute("UPDATE dining_tables SET status='ocupada' WHERE id=?", (table_id,))
            return order_id

    def get(self, order_id: int) -> sqlite3.Row:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if row is None:
            raise KeyError(f"No existe el pedido {order_id}")
        return row

    def items(self, order_id: int) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM order_items WHERE order_id=? ORDER BY id", (order_id,)
            ).fetchall()

    def open_orders(self, kind: str | None = None) -> list[sqlite3.Row]:
        sql = (
            "SELECT o.*, t.name AS table_name, "
            "(SELECT COALESCE(SUM(i.qty*i.unit_price_cents),0) FROM order_items i WHERE i.order_id=o.id) AS subtotal_cents, "
            "(SELECT COUNT(*) FROM order_items i WHERE i.order_id=o.id) AS items_count "
            "FROM orders o LEFT JOIN dining_tables t ON t.id=o.table_id "
            "WHERE o.status='abierta'"
        )
        params: tuple = ()
        if kind:
            sql += " AND o.kind=?"
            params = (kind,)
        sql += " ORDER BY o.id"
        with self.db.read() as connection:
            return connection.execute(sql, params).fetchall()

    def paid_orders(self, day: str) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT o.*, t.name AS table_name, "
                "(SELECT COALESCE(SUM(i.qty*i.unit_price_cents),0) FROM order_items i WHERE i.order_id=o.id) AS subtotal_cents, "
                "(SELECT GROUP_CONCAT(DISTINCT p.method) FROM payments p WHERE p.order_id=o.id) AS methods "
                "FROM orders o LEFT JOIN dining_tables t ON t.id=o.table_id "
                "WHERE o.status='cobrada' AND date(o.closed_at)=date(?) ORDER BY o.id DESC",
                (day,),
            ).fetchall()

    def open_order_for_table(self, table_id: int) -> sqlite3.Row | None:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM orders WHERE table_id=? AND status='abierta' ORDER BY id DESC LIMIT 1",
                (table_id,),
            ).fetchone()

    def add_item(
        self,
        order_id: int,
        product_id: int | None,
        name: str,
        qty: int,
        unit_price_cents: int,
        notes: str = "",
        kitchen_status: str = "pendiente",
    ) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO order_items(order_id, product_id, name, qty, unit_price_cents, notes, kitchen_status) "
                "VALUES(?,?,?,?,?,?,?)",
                (order_id, product_id, name, qty, unit_price_cents, notes, kitchen_status),
            )
            return int(cursor.lastrowid)

    def update_item(self, item_id: int, qty: int | None = None, notes: str | None = None) -> None:
        with self.db.tx() as connection:
            if qty is not None:
                connection.execute("UPDATE order_items SET qty=? WHERE id=?", (qty, item_id))
            if notes is not None:
                connection.execute("UPDATE order_items SET notes=? WHERE id=?", (notes, item_id))

    def delete_item(self, item_id: int) -> None:
        with self.db.tx() as connection:
            connection.execute("DELETE FROM order_items WHERE id=?", (item_id,))

    def get_item(self, item_id: int) -> sqlite3.Row:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM order_items WHERE id=?", (item_id,)).fetchone()
        if row is None:
            raise KeyError(f"No existe el platillo de la cuenta {item_id}")
        return row

    def set_item_status(self, item_id: int, status: str) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE order_items SET kitchen_status=? WHERE id=?", (status, item_id))

    def mark_printed(self, item_ids: Iterable[int]) -> None:
        ids = list(item_ids)
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        with self.db.tx() as connection:
            connection.execute(
                f"UPDATE order_items SET printed_at=datetime('now','localtime') WHERE id IN ({placeholders})", ids
            )

    def subtotal(self, order_id: int) -> int:
        value = self.db.scalar(
            "SELECT COALESCE(SUM(qty*unit_price_cents),0) FROM order_items WHERE order_id=?", (order_id,)
        )
        return int(value or 0)

    def set_tip(self, order_id: int, tip_cents: int) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE orders SET tip_cents=? WHERE id=?", (tip_cents, order_id))

    def set_table(self, order_id: int, table_id: int | None) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE orders SET table_id=? WHERE id=?", (table_id, order_id))
            if table_id:
                connection.execute("UPDATE dining_tables SET status='ocupada' WHERE id=?", (table_id,))

    def close(self, order_id: int, status: str = "cobrada", cash_session_id: int | None = None) -> None:
        with self.db.tx() as connection:
            row = connection.execute("SELECT table_id FROM orders WHERE id=?", (order_id,)).fetchone()
            connection.execute(
                "UPDATE orders SET status=?, closed_at=datetime('now','localtime'), cash_session_id=? WHERE id=?",
                (status, cash_session_id, order_id),
            )
            if row and row["table_id"]:
                connection.execute("UPDATE dining_tables SET status='libre' WHERE id=?", (row["table_id"],))

    def customer_summary(self, order_id: int) -> dict[str, Any]:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT o.*, t.name AS table_name FROM orders o LEFT JOIN dining_tables t ON t.id=o.table_id WHERE o.id=?",
                (order_id,),
            ).fetchone()
        return dict(row) if row else {}

    def kitchen_items(self) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT i.*, o.kind, o.status AS order_status, t.name AS table_name, o.customer_name, o.opened_at "
                "FROM order_items i JOIN orders o ON o.id=i.order_id "
                "LEFT JOIN dining_tables t ON t.id=o.table_id "
                "WHERE o.status='abierta' AND i.kitchen_status IN ('pendiente','preparando') "
                "ORDER BY o.id, i.id"
            ).fetchall()

    def items_by_ids(self, item_ids: Sequence[int]) -> list[sqlite3.Row]:
        ids = list(item_ids)
        if not ids:
            return []
        placeholders = ",".join("?" for _ in ids)
        with self.db.read() as connection:
            return connection.execute(
                f"SELECT * FROM order_items WHERE id IN ({placeholders}) ORDER BY id", ids
            ).fetchall()

    def move_items(self, item_ids: Sequence[int], target_order_id: int) -> None:
        ids = list(item_ids)
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        with self.db.tx() as connection:
            connection.execute(
                f"UPDATE order_items SET order_id=? WHERE id IN ({placeholders})", [target_order_id, *ids]
            )

    def copy_items(self, item_ids: Sequence[int], target_order_id: int) -> None:
        ids = list(item_ids)
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        with self.db.tx() as connection:
            connection.execute(
                f"INSERT INTO order_items(order_id, product_id, name, qty, unit_price_cents, notes, kitchen_status) "
                f"SELECT ?, product_id, name, qty, unit_price_cents, notes, kitchen_status FROM order_items "
                f"WHERE id IN ({placeholders})",
                [target_order_id, *ids],
            )

    def add_note(self, order_id: int, note: str) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE orders SET notes=? WHERE id=?", (note, order_id))


# --------------------------------------------------------------------------
# Pagos
# --------------------------------------------------------------------------


class PaymentRepo(BaseRepo):
    def add(
        self,
        order_id: int,
        method: str,
        amount_cents: int,
        tip_cents: int = 0,
        received_cents: int | None = None,
        change_cents: int = 0,
        reference: str = "",
        customer_id: int | None = None,
        cash_session_id: int | None = None,
    ) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO payments(order_id, method, amount_cents, tip_cents, received_cents, change_cents, "
                "reference, customer_id, cash_session_id) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    order_id,
                    method,
                    amount_cents,
                    tip_cents,
                    received_cents,
                    change_cents,
                    reference,
                    customer_id,
                    cash_session_id,
                ),
            )
            return int(cursor.lastrowid)

    def for_order(self, order_id: int) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM payments WHERE order_id=? ORDER BY id", (order_id,)
            ).fetchall()

    def cash_in_session(self, session_id: int) -> tuple[int, int]:
        """Cash sales without tips, and cash tips. Both together equal the drawer money."""
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(amount_cents - tip_cents),0) AS cash, COALESCE(SUM(tip_cents),0) AS tips "
                "FROM payments WHERE cash_session_id=? AND method='efectivo'",
                (session_id,),
            ).fetchone()
        return int(row["cash"]), int(row["tips"])

    def totals_by_method(self, start: str, end: str) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT method, COUNT(*) AS tickets, COALESCE(SUM(amount_cents),0) AS amount_cents, "
                "COALESCE(SUM(tip_cents),0) AS tip_cents FROM payments "
                "WHERE date(created_at) BETWEEN date(?) AND date(?) GROUP BY method ORDER BY amount_cents DESC",
                (start, end),
            ).fetchall()

    def tip_total(self, start: str, end: str) -> int:
        value = self.db.scalar(
            "SELECT COALESCE(SUM(tip_cents),0) FROM payments WHERE date(created_at) BETWEEN date(?) AND date(?)",
            (start, end),
        )
        return int(value or 0)

    def session_totals(self, session_id: int) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT method, COUNT(DISTINCT order_id) AS tickets, COALESCE(SUM(amount_cents),0) AS amount_cents, "
                "COALESCE(SUM(tip_cents),0) AS tip_cents FROM payments WHERE cash_session_id=? "
                "GROUP BY method ORDER BY amount_cents DESC",
                (session_id,),
            ).fetchall()

    def session_ticket_count(self, session_id: int) -> int:
        return int(
            self.db.scalar("SELECT COUNT(DISTINCT order_id) FROM payments WHERE cash_session_id=?", (session_id,))
            or 0
        )


# --------------------------------------------------------------------------
# Caja
# --------------------------------------------------------------------------


class CashRepo(BaseRepo):
    def current(self) -> sqlite3.Row | None:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM cash_sessions WHERE closed_at IS NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()

    def get(self, session_id: int) -> sqlite3.Row:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM cash_sessions WHERE id=?", (session_id,)).fetchone()
        if row is None:
            raise KeyError(f"No existe la caja {session_id}")
        return row

    def open(self, opening_cents: int, staff_id: int | None = None) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO cash_sessions(opening_cents, opened_by) VALUES(?,?)", (opening_cents, staff_id)
            )
            return int(cursor.lastrowid)

    def close(self, session_id: int, counted: int, expected: int, difference: int, staff_id: int | None, note: str = "") -> None:
        with self.db.tx() as connection:
            connection.execute(
                "UPDATE cash_sessions SET closed_at=datetime('now','localtime'), counted_cents=?, expected_cents=?, "
                "difference_cents=?, closed_by=?, note=? WHERE id=?",
                (counted, expected, difference, staff_id, note, session_id),
            )

    def add_movement(self, session_id: int, kind: str, amount_cents: int, reason: str) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO cash_movements(session_id, kind, amount_cents, reason) VALUES(?,?,?,?)",
                (session_id, kind, amount_cents, reason),
            )
            return int(cursor.lastrowid)

    def movements(self, session_id: int) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM cash_movements WHERE session_id=? ORDER BY id", (session_id,)
            ).fetchall()

    def movement_totals(self, session_id: int) -> tuple[int, int]:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(CASE WHEN kind='entrada' THEN amount_cents ELSE 0 END),0) AS entries, "
                "COALESCE(SUM(CASE WHEN kind='salida' THEN amount_cents ELSE 0 END),0) AS withdrawals "
                "FROM cash_movements WHERE session_id=?",
                (session_id,),
            ).fetchone()
        return int(row["entries"]), int(row["withdrawals"])

    def sessions(self, limit: int = 30) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM cash_sessions ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()


# --------------------------------------------------------------------------
# Gastos
# --------------------------------------------------------------------------


class ExpenseRepo(BaseRepo):
    def add(self, description: str, amount_cents: int, category: str = "General", session_id: int | None = None, staff_id: int | None = None) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO expenses(description, amount_cents, category, cash_session_id, created_by) VALUES(?,?,?,?,?)",
                (description, amount_cents, category, session_id, staff_id),
            )
            return int(cursor.lastrowid)

    def list(self, start: str | None = None, end: str | None = None, limit: int = 200) -> list[sqlite3.Row]:
        sql = "SELECT * FROM expenses"
        params: list[Any] = []
        if start and end:
            sql += " WHERE date(created_at) BETWEEN date(?) AND date(?)"
            params.extend([start, end])
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        with self.db.read() as connection:
            return connection.execute(sql, tuple(params)).fetchall()

    def total(self, start: str, end: str) -> int:
        value = self.db.scalar(
            "SELECT COALESCE(SUM(amount_cents),0) FROM expenses WHERE date(created_at) BETWEEN date(?) AND date(?)",
            (start, end),
        )
        return int(value or 0)

    def delete(self, expense_id: int) -> None:
        with self.db.tx() as connection:
            connection.execute("DELETE FROM expenses WHERE id=?", (expense_id,))


# --------------------------------------------------------------------------
# Clientes y fiado
# --------------------------------------------------------------------------


class CustomerRepo(BaseRepo):
    def create(self, name: str, phone: str = "", notes: str = "") -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO customers(name, phone, notes) VALUES(?,?,?)", (name, phone, notes)
            )
            return int(cursor.lastrowid)

    def get(self, customer_id: int) -> sqlite3.Row:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        if row is None:
            raise KeyError(f"No existe el cliente {customer_id}")
        return row

    def find_by_name(self, name: str) -> sqlite3.Row | None:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM customers WHERE name=? COLLATE NOCASE", (name.strip(),)
            ).fetchone()

    def list(self, search: str = "") -> list[sqlite3.Row]:
        with self.db.read() as connection:
            if search:
                return connection.execute(
                    "SELECT * FROM customers WHERE name LIKE ? ORDER BY balance_cents DESC, name",
                    (f"%{search.strip()}%",),
                ).fetchall()
            return connection.execute("SELECT * FROM customers ORDER BY balance_cents DESC, name").fetchall()

    def update(self, customer_id: int, name: str | None = None, phone: str | None = None, notes: str | None = None) -> None:
        with self.db.tx() as connection:
            if name is not None:
                connection.execute("UPDATE customers SET name=? WHERE id=?", (name, customer_id))
            if phone is not None:
                connection.execute("UPDATE customers SET phone=? WHERE id=?", (phone, customer_id))
            if notes is not None:
                connection.execute("UPDATE customers SET notes=? WHERE id=?", (notes, customer_id))

    def add_balance(self, customer_id: int, delta_cents: int) -> int:
        with self.db.tx() as connection:
            connection.execute(
                "UPDATE customers SET balance_cents=balance_cents+? WHERE id=?", (delta_cents, customer_id)
            )
            row = connection.execute("SELECT balance_cents FROM customers WHERE id=?", (customer_id,)).fetchone()
        return int(row["balance_cents"]) if row else 0

    def set_balance(self, customer_id: int, balance_cents: int) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE customers SET balance_cents=? WHERE id=?", (balance_cents, customer_id))


class CreditRepo(BaseRepo):
    def add_entry(self, customer_id: int, kind: str, amount_cents: int, note: str = "", order_id: int | None = None) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO credit_entries(customer_id, kind, amount_cents, note, order_id) VALUES(?,?,?,?,?)",
                (customer_id, kind, amount_cents, note, order_id),
            )
            return int(cursor.lastrowid)

    def entries(self, customer_id: int, limit: int = 100) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM credit_entries WHERE customer_id=? ORDER BY id DESC LIMIT ?",
                (customer_id, limit),
            ).fetchall()

    def charges_total(self, customer_id: int) -> int:
        value = self.db.scalar(
            "SELECT COALESCE(SUM(amount_cents),0) FROM credit_entries WHERE customer_id=? AND kind='cargo'",
            (customer_id,),
        )
        return int(value or 0)

    def payments_total(self, customer_id: int) -> int:
        value = self.db.scalar(
            "SELECT COALESCE(SUM(amount_cents),0) FROM credit_entries WHERE customer_id=? AND kind='abono'",
            (customer_id,),
        )
        return int(value or 0)


# --------------------------------------------------------------------------
# Inventario
# --------------------------------------------------------------------------


class InventoryRepo(BaseRepo):
    def items(self, active_only: bool = True) -> list[sqlite3.Row]:
        sql = "SELECT * FROM inventory_items"
        if active_only:
            sql += " WHERE active=1"
        sql += " ORDER BY name"
        with self.db.read() as connection:
            return connection.execute(sql).fetchall()

    def get(self, item_id: int) -> sqlite3.Row:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM inventory_items WHERE id=?", (item_id,)).fetchone()
        if row is None:
            raise KeyError(f"No existe el insumo {item_id}")
        return row

    def create(self, name: str, unit: str = "pieza", stock: float = 0.0, min_stock: float = 0.0, cost_cents: int = 0) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO inventory_items(name, unit, stock, min_stock, cost_cents) VALUES(?,?,?,?,?)",
                (name, unit, stock, min_stock, cost_cents),
            )
            return int(cursor.lastrowid)

    def update(self, item_id: int, name: str | None = None, unit: str | None = None, min_stock: float | None = None, cost_cents: int | None = None) -> None:
        with self.db.tx() as connection:
            if name is not None:
                connection.execute("UPDATE inventory_items SET name=? WHERE id=?", (name, item_id))
            if unit is not None:
                connection.execute("UPDATE inventory_items SET unit=? WHERE id=?", (unit, item_id))
            if min_stock is not None:
                connection.execute("UPDATE inventory_items SET min_stock=? WHERE id=?", (min_stock, item_id))
            if cost_cents is not None:
                connection.execute("UPDATE inventory_items SET cost_cents=? WHERE id=?", (cost_cents, item_id))

    def set_stock(self, item_id: int, stock: float) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE inventory_items SET stock=? WHERE id=?", (stock, item_id))

    def add_movement(self, item_id: int, qty: float, kind: str, note: str = "") -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO inventory_movements(item_id, qty, kind, note) VALUES(?,?,?,?)",
                (item_id, qty, kind, note),
            )
            connection.execute(
                "UPDATE inventory_items SET stock=stock+? WHERE id=?", (qty, item_id)
            )
            return int(cursor.lastrowid)

    def movements(self, item_id: int, limit: int = 100) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM inventory_movements WHERE item_id=? ORDER BY id DESC LIMIT ?",
                (item_id, limit),
            ).fetchall()

    def low_stock(self) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM inventory_items WHERE active=1 AND stock <= min_stock ORDER BY name"
            ).fetchall()

    def ingredients(self, product_id: int) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT r.*, i.name, i.unit FROM product_ingredients r "
                "JOIN inventory_items i ON i.id=r.item_id WHERE r.product_id=?",
                (product_id,),
            ).fetchall()

    def set_ingredients(self, product_id: int, rows: Sequence[tuple[int, float]]) -> None:
        with self.db.tx() as connection:
            connection.execute("DELETE FROM product_ingredients WHERE product_id=?", (product_id,))
            connection.executemany(
                "INSERT INTO product_ingredients(product_id, item_id, qty) VALUES(?,?,?)",
                [(product_id, item_id, float(qty)) for item_id, qty in rows],
            )


# --------------------------------------------------------------------------
# Empleados
# --------------------------------------------------------------------------


class StaffRepo(BaseRepo):
    def list(self, only_active: bool = False) -> list[sqlite3.Row]:
        sql = "SELECT * FROM staff"
        if only_active:
            sql += " WHERE active=1"
        sql += " ORDER BY active DESC, name"
        with self.db.read() as connection:
            return connection.execute(sql).fetchall()

    def get(self, staff_id: int) -> sqlite3.Row:
        with self.db.read() as connection:
            row = connection.execute("SELECT * FROM staff WHERE id=?", (staff_id,)).fetchone()
        if row is None:
            raise KeyError(f"No existe el empleado {staff_id}")
        return row

    def by_pin_hash(self, pin_hash: str) -> sqlite3.Row | None:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM staff WHERE pin_hash=? AND active=1", (pin_hash,)
            ).fetchone()

    def active_with_pin(self) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute("SELECT * FROM staff WHERE active=1 ORDER BY id").fetchall()

    def create(self, name: str, role: str, pin_hash: str, pin_salt: str, username: str | None = None) -> int:
        with self.db.tx() as connection:
            cursor = connection.execute(
                "INSERT INTO staff(name, role, pin_hash, pin_salt, username) VALUES(?,?,?,?,?)",
                (name, role, pin_hash, pin_salt, username),
            )
            return int(cursor.lastrowid)

    def by_username(self, username: str) -> sqlite3.Row | None:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT * FROM staff WHERE username=? COLLATE NOCASE AND active=1", (username,)
            ).fetchone()

    def delete(self, staff_id: int) -> None:
        with self.db.tx() as connection:
            connection.execute("DELETE FROM staff WHERE id=?", (staff_id,))

    def set_pin(self, staff_id: int, pin_hash: str, pin_salt: str) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE staff SET pin_hash=?, pin_salt=? WHERE id=?", (pin_hash, pin_salt, staff_id))

    def set_active(self, staff_id: int, active: bool) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE staff SET active=? WHERE id=?", (1 if active else 0, staff_id))

    def set_role(self, staff_id: int, role: str) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE staff SET role=? WHERE id=?", (role, staff_id))

    def rename(self, staff_id: int, name: str) -> None:
        with self.db.tx() as connection:
            connection.execute("UPDATE staff SET name=? WHERE id=?", (name, staff_id))

    def count_active(self) -> int:
        return int(self.db.scalar("SELECT COUNT(*) FROM staff WHERE active=1") or 0)


# --------------------------------------------------------------------------
# Reportes
# --------------------------------------------------------------------------


class ReportRepo(BaseRepo):
    def sales_summary(self, start: str, end: str) -> dict[str, Any]:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT COUNT(DISTINCT o.id) AS tickets, COALESCE(SUM(i.qty*i.unit_price_cents),0) AS subtotal, "
                "COALESCE(SUM(o.tip_cents),0) AS tips "
                "FROM orders o LEFT JOIN order_items i ON i.order_id=o.id "
                "WHERE o.status='cobrada' AND date(o.closed_at) BETWEEN date(?) AND date(?)",
                (start, end),
            ).fetchone()
            paid = connection.execute(
                "SELECT COALESCE(SUM(p.amount_cents),0) AS paid FROM payments p "
                "WHERE date(p.created_at) BETWEEN date(?) AND date(?)",
                (start, end),
            ).fetchone()
        return {
            "tickets": int(row["tickets"] or 0),
            "subtotal_cents": int(row["subtotal"] or 0),
            "tips_cents": int(row["tips"] or 0),
            "paid_cents": int(paid["paid"] or 0),
        }

    def top_products(self, start: str, end: str, limit: int = 10) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT i.name, SUM(i.qty) AS qty, SUM(i.qty*i.unit_price_cents) AS total_cents "
                "FROM order_items i JOIN orders o ON o.id=i.order_id "
                "WHERE o.status='cobrada' AND date(o.closed_at) BETWEEN date(?) AND date(?) "
                "GROUP BY i.name ORDER BY qty DESC LIMIT ?",
                (start, end, limit),
            ).fetchall()

    def sales_by_day(self, start: str, end: str) -> list[sqlite3.Row]:
        with self.db.read() as connection:
            return connection.execute(
                "SELECT date(o.closed_at) AS day, COUNT(DISTINCT o.id) AS tickets, "
                "COALESCE(SUM(i.qty*i.unit_price_cents),0) AS subtotal_cents, COALESCE(SUM(o.tip_cents),0) AS tips "
                "FROM orders o LEFT JOIN order_items i ON i.order_id=o.id "
                "WHERE o.status='cobrada' AND date(o.closed_at) BETWEEN date(?) AND date(?) "
                "GROUP BY day ORDER BY day",
                (start, end),
            ).fetchall()

    def credit_summary(self) -> dict[str, int]:
        with self.db.read() as connection:
            row = connection.execute(
                "SELECT COALESCE(SUM(balance_cents),0) AS total, "
                "SUM(CASE WHEN balance_cents>0 THEN 1 ELSE 0 END) AS debtors FROM customers"
            ).fetchone()
        return {"total_cents": int(row["total"] or 0), "debtors": int(row["debtors"] or 0)}
