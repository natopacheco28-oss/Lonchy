import zipfile

import pytest

from lonchi.core.errors import BackupError


def test_create_backup_contains_database(ctx):
    info = ctx.backups.create("prueba")
    assert info["name"].endswith(".zip")
    with zipfile.ZipFile(info["path"]) as archive:
        assert "lonchi.db" in archive.namelist()
        assert "info.json" in archive.namelist()
    assert ctx.backups.list_backups()[0]["name"] == info["name"]


def test_restore_brings_back_old_data(ctx, product_id, open_cash):
    order_id = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(order_id, product_id, 1)
    ctx.payments.pay_with_cash(order_id, 1800)
    backup = ctx.backups.create("antes-de-borrar")

    extra = ctx.orders.start_order(kind="mostrador")
    ctx.orders.add_product(extra, product_id, 5)
    assert len(ctx.orders.open_orders()) == 1

    result = ctx.backups.restore(backup["path"])
    assert result["safety"]
    refreshed = __import__("lonchi.services.context", fromlist=["build_context"]).build_context(
        root=ctx.paths.root, auto_backup=False
    )
    assert refreshed.orders.get(order_id)["status"] == "cobrada"
    assert refreshed.orders.open_orders() == []


def test_restore_rejects_broken_file(ctx, tmp_path):
    broken = tmp_path / "roto.zip"
    broken.write_bytes(b"no es un zip")
    with pytest.raises(BackupError):
        ctx.backups.restore(broken)


def test_restore_rejects_foreign_zip(ctx, tmp_path):
    foreign = tmp_path / "ajeno.zip"
    with zipfile.ZipFile(foreign, "w") as archive:
        archive.writestr("otra-cosa.txt", "hola")
    with pytest.raises(BackupError):
        ctx.backups.restore(foreign)


def test_auto_backup_respects_interval(ctx):
    first = ctx.backups.auto_backup_if_needed(hours=12)
    assert first is not None
    second = ctx.backups.auto_backup_if_needed(hours=12)
    assert second is None


def test_prune_keeps_recent(ctx):
    for index in range(4):
        ctx.backups.create(f"prueba-{index}")
    removed = ctx.backups.prune(keep=2)
    assert removed == 2
    assert len(ctx.backups.list_backups()) == 2
