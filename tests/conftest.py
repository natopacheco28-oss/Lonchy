import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lonchi.services.context import build_context  # noqa: E402


@pytest.fixture
def ctx(tmp_path):
    return build_context(root=tmp_path, auto_backup=False)


@pytest.fixture
def product_id(ctx):
    for product in ctx.catalog.list_products():
        if product["name"] == "Tacos":
            return int(product["id"])
    raise AssertionError("Falta el platillo de prueba Tacos")


@pytest.fixture
def open_cash(ctx):
    session_id = ctx.cash.open_session(50000)
    return session_id


@pytest.fixture
def order_with_tacos(ctx, product_id):
    order_id = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(order_id, product_id, 2)
    return order_id
