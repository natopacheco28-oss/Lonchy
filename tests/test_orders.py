import pytest

from lonchi.core.errors import ValidationError


def test_add_product_and_total(ctx, product_id):
    order_id = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(order_id, product_id, 2)
    assert ctx.orders.subtotal(order_id) == 3600
    ctx.orders.change_qty(ctx.orders.items(order_id)[0]["id"], 1)
    assert ctx.orders.subtotal(order_id) == 5400


def test_sold_out_product_cannot_be_sold(ctx, product_id):
    ctx.catalog.set_sold_out(product_id, True)
    order_id = ctx.orders.start_order(kind="mostrador")
    with pytest.raises(ValidationError) as error:
        ctx.orders.add_product(order_id, product_id)
    assert "agotó" in str(error.value)


def test_daily_menu_price_is_used(ctx, product_id):
    ctx.catalog.set_daily_menu(product_id, 1500)
    order_id = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(order_id, product_id)
    assert ctx.orders.subtotal(order_id) == 1500


def test_notes_and_remove_item(ctx, product_id):
    order_id = ctx.orders.start_order(kind="mostrador")
    item_id = ctx.orders.add_product(order_id, product_id)
    ctx.orders.set_note(item_id, "Sin cebolla")
    assert ctx.orders.items(order_id)[0]["notes"] == "Sin cebolla"
    ctx.orders.remove_item(item_id)
    assert ctx.orders.items(order_id) == []


def test_table_order_and_move(ctx, product_id):
    tables = ctx.orders.list_tables()
    first, second = tables[0]["id"], tables[1]["id"]
    order_id = ctx.orders.start_order(kind="mesa", table_id=first)
    ctx.orders.add_product(order_id, product_id, 1)
    assert any(table["id"] == first and table["status"] == "ocupada" for table in ctx.orders.list_tables())
    ctx.orders.move_order(order_id, second)
    refreshed = {table["id"]: table for table in ctx.orders.list_tables()}
    assert refreshed[first]["status"] == "libre"
    assert refreshed[second]["status"] == "ocupada"
    assert ctx.orders.open_order_for_table(second) == order_id


def test_merge_orders_moves_dishes(ctx, product_id):
    target = ctx.orders.start_order(kind="mesa", table_id=ctx.orders.list_tables()[0]["id"])
    source = ctx.orders.start_order(kind="mesa", table_id=ctx.orders.list_tables()[1]["id"])
    ctx.orders.add_product(target, product_id, 1)
    ctx.orders.add_product(source, product_id, 2)
    ctx.orders.merge_orders(source, target)
    assert ctx.orders.subtotal(target) == 5400
    assert ctx.orders.get(source)["status"] == "cancelada"
    assert ctx.orders.items(source) == []


def test_split_keeps_at_least_one_dish(ctx, product_id):
    order_id = ctx.orders.start_order(kind="mesa", table_id=ctx.orders.list_tables()[0]["id"])
    ctx.orders.add_product(order_id, product_id, 1)
    ctx.orders.add_product(order_id, product_id, 2)
    items = ctx.orders.items(order_id)
    new_id = ctx.orders.split_items(order_id, [items[0]["id"]])
    assert ctx.orders.subtotal(new_id) == 1800
    assert ctx.orders.subtotal(order_id) == 3600
    with pytest.raises(ValidationError):
        ctx.orders.split_items(order_id, [item["id"] for item in ctx.orders.items(order_id)])


def test_kitchen_status_flow(ctx, product_id):
    order_id = ctx.orders.start_order(kind="mesa", table_id=ctx.orders.list_tables()[0]["id"])
    item_id = ctx.orders.add_product(order_id, product_id, 1)
    board = ctx.orders.kitchen_board()
    assert len(board) == 1
    ctx.orders.set_item_status(item_id, "preparando")
    ctx.orders.set_item_status(item_id, "lista")
    ctx.orders.set_item_status(item_id, "entregada")
    assert ctx.orders.kitchen_board() == []


def test_cancel_order_frees_table(ctx, product_id):
    table_id = ctx.orders.list_tables()[0]["id"]
    order_id = ctx.orders.start_order(kind="mesa", table_id=table_id)
    ctx.orders.add_product(order_id, product_id, 1)
    ctx.orders.cancel_order(order_id)
    table = {row["id"]: row for row in ctx.orders.list_tables()}[table_id]
    assert table["status"] == "libre"


def test_package_keeps_components_in_note(ctx):
    package_id = ctx.catalog.save_product(
        None,
        "Paquete comida corrida",
        "Comida",
        9900,
        is_package=True,
        components=[("Sopa", 1, None), ("Guisado", 1, None), ("Agua fresca", 1, None)],
    )
    order_id = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(order_id, package_id)
    item = ctx.orders.items(order_id)[0]
    assert "Incluye" in item["notes"]
    assert ctx.orders.subtotal(order_id) == 9900
