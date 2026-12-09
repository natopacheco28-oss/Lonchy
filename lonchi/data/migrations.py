"""Migraciones numeradas. Se aplican en orden y se registran en PRAGMA user_version."""

from __future__ import annotations

from dataclasses import dataclass

from .db import Database


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str


MIGRATIONS: tuple[Migration, ...] = (
    Migration(
        1,
        "tablas_base",
        """
        CREATE TABLE settings(
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE staff(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('dueno','cajero','cocina')),
            pin_hash TEXT NOT NULL,
            pin_salt TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE products(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'Comida',
            price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
            active INTEGER NOT NULL DEFAULT 1,
            sold_out INTEGER NOT NULL DEFAULT 0,
            is_package INTEGER NOT NULL DEFAULT 0,
            photo_path TEXT,
            sku TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX idx_products_category ON products(category);
        CREATE INDEX idx_products_active ON products(active, sold_out);

        CREATE TABLE package_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            package_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
            product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
            name TEXT NOT NULL,
            qty INTEGER NOT NULL DEFAULT 1 CHECK(qty > 0)
        );

        CREATE TABLE daily_menu(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            menu_date TEXT NOT NULL,
            product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
            price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
            available INTEGER NOT NULL DEFAULT 1,
            UNIQUE(menu_date, product_id)
        );

        CREATE TABLE dining_tables(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            area TEXT,
            status TEXT NOT NULL DEFAULT 'libre' CHECK(status IN ('libre','ocupada','por_cobrar'))
        );

        CREATE TABLE cash_sessions(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            opened_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            closed_at TEXT,
            opening_cents INTEGER NOT NULL DEFAULT 0 CHECK(opening_cents >= 0),
            counted_cents INTEGER,
            expected_cents INTEGER,
            difference_cents INTEGER,
            note TEXT,
            opened_by INTEGER REFERENCES staff(id) ON DELETE SET NULL,
            closed_by INTEGER REFERENCES staff(id) ON DELETE SET NULL
        );

        CREATE TABLE customers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            phone TEXT,
            notes TEXT,
            balance_cents INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE orders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL DEFAULT 'mostrador' CHECK(kind IN ('mostrador','llevar','domicilio','mesa')),
            table_id INTEGER REFERENCES dining_tables(id) ON DELETE SET NULL,
            status TEXT NOT NULL DEFAULT 'abierta' CHECK(status IN ('abierta','cobrada','cancelada')),
            customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
            customer_name TEXT,
            address TEXT,
            phone TEXT,
            notes TEXT,
            tip_cents INTEGER NOT NULL DEFAULT 0,
            cash_session_id INTEGER REFERENCES cash_sessions(id) ON DELETE SET NULL,
            opened_by INTEGER REFERENCES staff(id) ON DELETE SET NULL,
            opened_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
            closed_at TEXT
        );
        CREATE INDEX idx_orders_status ON orders(status);
        CREATE INDEX idx_orders_opened_at ON orders(opened_at);
        CREATE INDEX idx_orders_table ON orders(table_id, status);

        CREATE TABLE order_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
            product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
            name TEXT NOT NULL,
            qty INTEGER NOT NULL CHECK(qty > 0),
            unit_price_cents INTEGER NOT NULL CHECK(unit_price_cents >= 0),
            notes TEXT NOT NULL DEFAULT '',
            kitchen_status TEXT NOT NULL DEFAULT 'pendiente'
                CHECK(kitchen_status IN ('pendiente','preparando','lista','entregada')),
            printed_at TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX idx_items_order ON order_items(order_id);
        CREATE INDEX idx_items_kitchen ON order_items(kitchen_status);

        CREATE TABLE payments(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
            method TEXT NOT NULL CHECK(method IN ('efectivo','tarjeta','transferencia','fiado')),
            amount_cents INTEGER NOT NULL CHECK(amount_cents >= 0),
            tip_cents INTEGER NOT NULL DEFAULT 0,
            received_cents INTEGER,
            change_cents INTEGER NOT NULL DEFAULT 0,
            reference TEXT,
            customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
            cash_session_id INTEGER REFERENCES cash_sessions(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX idx_payments_order ON payments(order_id);
        CREATE INDEX idx_payments_date ON payments(created_at);

        CREATE TABLE cash_movements(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES cash_sessions(id) ON DELETE CASCADE,
            kind TEXT NOT NULL CHECK(kind IN ('entrada','salida')),
            amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
            reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX idx_cash_movements_session ON cash_movements(session_id);

        CREATE TABLE expenses(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            description TEXT NOT NULL,
            amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
            category TEXT NOT NULL DEFAULT 'General',
            cash_session_id INTEGER REFERENCES cash_sessions(id) ON DELETE SET NULL,
            created_by INTEGER REFERENCES staff(id) ON DELETE SET NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX idx_expenses_date ON expenses(created_at);

        CREATE TABLE credit_entries(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
            kind TEXT NOT NULL CHECK(kind IN ('cargo','abono')),
            amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
            order_id INTEGER REFERENCES orders(id) ON DELETE SET NULL,
            note TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX idx_credit_customer ON credit_entries(customer_id);

        CREATE TABLE inventory_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            unit TEXT NOT NULL DEFAULT 'pieza',
            stock REAL NOT NULL DEFAULT 0,
            min_stock REAL NOT NULL DEFAULT 0,
            cost_cents INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE product_ingredients(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
            item_id INTEGER NOT NULL REFERENCES inventory_items(id) ON DELETE CASCADE,
            qty REAL NOT NULL CHECK(qty > 0),
            UNIQUE(product_id, item_id)
        );

        CREATE TABLE inventory_movements(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL REFERENCES inventory_items(id) ON DELETE CASCADE,
            qty REAL NOT NULL,
            kind TEXT NOT NULL CHECK(kind IN ('entrada','salida','venta','ajuste')),
            note TEXT,
            created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX idx_inventory_movements ON inventory_movements(item_id, created_at);
        """,
    ),
    Migration(
        2,
        "datos_iniciales",
        """
        INSERT INTO settings(key, value) VALUES
            ('business_name', 'Mi lonchería'),
            ('business_address', ''),
            ('business_phone', ''),
            ('ticket_footer', '¡Gracias por su visita!'),
            ('printer_width_mm', '80'),
            ('inventory_enabled', '1'),
            ('tip_suggested_percent', '10');

        INSERT INTO products(name, category, price_cents) VALUES
            ('Comida corrida', 'Comida', 8500),
            ('Enchiladas', 'Comida', 7500),
            ('Pollo asado', 'Comida', 9500),
            ('Sopes', 'Antojitos', 4500),
            ('Tacos', 'Antojitos', 1800),
            ('Quesadilla', 'Antojitos', 3500),
            ('Torta', 'Antojitos', 5500),
            ('Agua fresca', 'Bebidas', 2200),
            ('Refresco', 'Bebidas', 2500),
            ('Café', 'Bebidas', 2000),
            ('Agua', 'Bebidas', 1500),
            ('Arroz', 'Extras', 2500),
            ('Frijoles', 'Extras', 2500),
            ('Flan', 'Postres', 3000),
            ('Gelatina', 'Postres', 2000);

        INSERT INTO dining_tables(name, area) VALUES
            ('Mesa 1', 'Salón'), ('Mesa 2', 'Salón'), ('Mesa 3', 'Salón'), ('Mesa 4', 'Salón'),
            ('Mesa 5', 'Salón'), ('Mesa 6', 'Terraza'), ('Mesa 7', 'Terraza'), ('Mesa 8', 'Terraza');
        """,
    ),
    Migration(
        3,
        "usuario_de_acceso",
        """
        ALTER TABLE staff ADD COLUMN username TEXT;
        UPDATE staff SET username = lower(replace(replace(replace(name, ' ', ''), '.', ''), 'á', 'a')) || id
            WHERE username IS NULL;
        CREATE UNIQUE INDEX IF NOT EXISTS idx_staff_username ON staff(username);
        """,
    ),
)


def current_version(db: Database) -> int:
    value = db.scalar("PRAGMA user_version")
    return int(value or 0)


def migrate(db: Database) -> int:
    """Apply pending migrations. Returns the resulting version."""
    version = current_version(db)
    for migration in MIGRATIONS:
        if migration.version <= version:
            continue
        with db.tx() as connection:
            connection.executescript(migration.sql)
            connection.execute(f"PRAGMA user_version = {int(migration.version)}")
        version = migration.version
    return version
