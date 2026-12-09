import pytest

from lonchi.core.errors import ValidationError


def test_movements_change_stock(ctx):
    item_id = ctx.inventory.create_item("Tortillas", "kilo", 10, 3)
    ctx.inventory.add_movement(item_id, 2, "entrada", "Compra")
    ctx.inventory.add_movement(item_id, 4, "salida", "Servicio")
    assert ctx.inventory.get(item_id)["stock"] == pytest.approx(8)
    assert ctx.inventory.get(item_id)["stock"] > ctx.inventory.get(item_id)["min_stock"]


def test_cannot_take_more_than_stock(ctx):
    item_id = ctx.inventory.create_item("Frijol", "kilo", 2, 1)
    with pytest.raises(ValidationError):
        ctx.inventory.add_movement(item_id, 5, "salida", "Servicio")


def test_adjust_sets_exact_stock(ctx):
    item_id = ctx.inventory.create_item("Arroz", "kilo", 3, 1)
    ctx.inventory.add_movement(item_id, 9, "ajuste", "Conteo físico")
    assert ctx.inventory.get(item_id)["stock"] == pytest.approx(9)


def test_low_stock_alert(ctx):
    item_id = ctx.inventory.create_item("Salsa", "litro", 1, 3)
    alerts = ctx.inventory.low_stock()
    assert any(row["id"] == item_id for row in alerts)


def test_recipe_deducts_on_sale(ctx, product_id, open_cash):
    item_id = ctx.inventory.create_item("Tortilla", "pieza", 100, 10)
    ctx.inventory.set_recipe(product_id, [(item_id, 3)])
    order_id = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(order_id, product_id, 2)
    ctx.payments.pay_with_cash(order_id, 3600)
    assert ctx.inventory.get(item_id)["stock"] == pytest.approx(94)
    movements = ctx.inventory.movements(item_id)
    assert movements[0]["kind"] == "venta"


def test_inventory_can_be_disabled(ctx, product_id, open_cash):
    item_id = ctx.inventory.create_item("Tortilla", "pieza", 100, 10)
    ctx.inventory.set_recipe(product_id, [(item_id, 1)])
    ctx.inventory.set_enabled(False)
    order_id = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(order_id, product_id, 1)
    ctx.payments.pay_with_cash(order_id, 1800)
    assert ctx.inventory.get(item_id)["stock"] == pytest.approx(100)


def test_recipe_rejects_zero_qty(ctx):
    item_id = ctx.inventory.create_item("Cebolla", "kilo", 1, 0)
    with pytest.raises(ValidationError):
        ctx.inventory.set_recipe(1, [(item_id, 0)])
