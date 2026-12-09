import sqlite3

import pytest

from lonchi.core.models import PaymentLine
from lonchi.data.db import Database
from lonchi.data.migrations import current_version, migrate
from lonchi.services.context import build_context


def test_sale_survives_restart(ctx, order_with_tacos, open_cash, tmp_path):
    ctx.payments.pay_with_cash(order_with_tacos, 4000, tip_cents=200)
    ctx.db.close()
    reopened = build_context(root=tmp_path, auto_backup=False)
    order = reopened.orders.get(order_with_tacos)
    assert order["status"] == "cobrada"
    assert order["tip_cents"] == 200
    items = reopened.orders.items(order_with_tacos)
    assert items[0]["qty"] == 2
    assert reopened.orders.subtotal(order_with_tacos) == 3600


def test_schema_version_and_integrity(ctx):
    assert current_version(ctx.db) >= 2
    assert ctx.db.integrity_ok() is True


def test_migrate_is_idempotent(ctx):
    first = migrate(ctx.db)
    second = migrate(ctx.db)
    assert first == second == current_version(ctx.db)


def test_nested_transaction_rolls_back_everything(ctx, product_id):
    order_id = ctx.orders.start_order(kind="mostrador")
    with pytest.raises(RuntimeError):
        with ctx.db.tx():
            ctx.orders.add_product(order_id, product_id, 1)
            ctx.orders.note_order(order_id, "nota que no debe quedar")
            raise RuntimeError("falla simulada")
    assert ctx.orders.items(order_id) == []
    assert ctx.orders.get(order_id)["notes"] is None


def test_wal_mode_is_enabled(ctx):
    connection = sqlite3.connect(ctx.paths.db_file)
    try:
        mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
    finally:
        connection.close()
    assert mode.lower() == "wal"


def test_backup_copy_is_readable(ctx, order_with_tacos, tmp_path):
    target = tmp_path / "copia.db"
    ctx.db.backup_to(target)
    copy = Database(target)
    assert copy.integrity_ok()
    assert copy.scalar("SELECT COUNT(*) FROM orders") == 1


def test_foreign_keys_are_enforced(ctx):
    with pytest.raises(sqlite3.IntegrityError):
        with ctx.db.tx() as connection:
            connection.execute(
                "INSERT INTO order_items(order_id, name, qty, unit_price_cents) VALUES(99999,'Fantasma',1,100)"
            )


def test_payment_is_atomic_when_fiado_customer_is_missing(ctx, order_with_tacos):
    from lonchi.data.repos import PaymentRepo

    with pytest.raises(Exception):
        ctx.payments.pay_order(order_with_tacos, [PaymentLine("fiado", 3600)])
    assert PaymentRepo(ctx.db).for_order(order_with_tacos) == []
    assert ctx.orders.get(order_with_tacos)["status"] == "abierta"
