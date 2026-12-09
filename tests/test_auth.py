import pytest

from lonchi.core.errors import PermissionDenied, ValidationError
from lonchi.services.auth import AuthService, check_pin, hash_pin


def test_pin_hash_roundtrip():
    pin_hash, salt = hash_pin("1234")
    assert pin_hash != "1234"
    assert check_pin("1234", pin_hash, salt)
    assert not check_pin("4321", pin_hash, salt)


def test_create_and_login(ctx):
    staff_id = ctx.auth.create_staff("Ana", "cajero", "2468")
    staff = ctx.auth.login("2468")
    assert staff is not None
    assert staff.id == staff_id
    assert staff.name == "Ana"
    assert ctx.auth.login("1111") is None


def test_no_default_pin(ctx):
    """Without employees, no PIN opens the app: there is no hidden master PIN."""
    assert ctx.auth.has_staff() is False
    assert ctx.auth.login("0000") is None
    assert ctx.auth.login("1234") is None


def test_permissions_by_role(ctx):
    ctx.auth.create_staff("Dueña", "dueno", "1111")
    ctx.auth.create_staff("Cocinero", "cocina", "2222")
    owner = ctx.auth.login("1111")
    cook = ctx.auth.login("2222")
    assert owner.can("reports")
    assert not cook.can("reports")
    assert cook.can("kitchen")
    with pytest.raises(PermissionDenied):
        AuthService.require(cook, "staff")
    AuthService.require(owner, "staff")


def test_setup_mode_allows_work():
    assert AuthService.can(None, "reports") is True


def test_invalid_pin_is_rejected(ctx):
    with pytest.raises(ValidationError):
        ctx.auth.create_staff("Beto", "cajero", "12")
    with pytest.raises(ValidationError):
        ctx.auth.create_staff("Beto", "cajero", "abcd")
    with pytest.raises(ValidationError):
        ctx.auth.create_staff("", "cajero", "1234")


def test_change_pin(ctx):
    staff_id = ctx.auth.create_staff("Luis", "cajero", "1234")
    ctx.auth.change_pin(staff_id, "9876")
    assert ctx.auth.login("1234") is None
    assert ctx.auth.login("9876").name == "Luis"


def test_cannot_deactivate_last_employee(ctx):
    ctx.auth.create_staff("Única", "dueno", "1234")
    staff = ctx.auth.login("1234")
    with pytest.raises(ValidationError):
        ctx.auth.set_active(staff.id, False)


def test_deactivated_employee_cannot_login(ctx):
    ctx.auth.create_staff("Dueña", "dueno", "1111")
    staff_id = ctx.auth.create_staff("Temporal", "cajero", "3333")
    ctx.auth.set_active(staff_id, False)
    assert ctx.auth.login("3333") is None
