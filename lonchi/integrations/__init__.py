"""Puntos de extensión para funciones que necesitan un proveedor externo.

Aquí no se simula nada: si no hay configuración, las funciones avisan que no
están configuradas y no envían datos a ningún lado.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from lonchi.core.errors import IntegrationNotConfigured


@runtime_checkable
class CfdiProvider(Protocol):
    """Timbrado de CFDI 4.0 con un PAC autorizado."""

    name: str

    def stamp(self, sale: dict, customer: dict) -> dict:
        ...

    def cancel(self, uuid: str, reason: str) -> dict:
        ...


@runtime_checkable
class WhatsAppOrderChannel(Protocol):
    """Recepción de pedidos por WhatsApp Business API."""

    def build_link(self, phone: str, message: str) -> str:
        ...

    def fetch_orders(self) -> list[dict]:
        ...


@runtime_checkable
class QrMenuPublisher(Protocol):
    """Publicación del menú para código QR (sitio local o página estática)."""

    def publish(self, menu_html: str) -> str:
        ...


class NotConfiguredCfdi:
    name = "no configurado"

    def stamp(self, sale: dict, customer: dict) -> dict:
        raise IntegrationNotConfigured(
            "El timbrado CFDI no está configurado. Guarda los datos del negocio y el RFC para conectarlo después."
        )

    def cancel(self, uuid: str, reason: str) -> dict:
        raise IntegrationNotConfigured("El timbrado CFDI no está configurado.")


class NotConfiguredWhatsApp:
    def build_link(self, phone: str, message: str) -> str:
        raise IntegrationNotConfigured("Los pedidos por WhatsApp todavía no están configurados.")

    def fetch_orders(self) -> list[dict]:
        raise IntegrationNotConfigured("Los pedidos por WhatsApp todavía no están configurados.")


def integration_status() -> dict[str, str]:
    """Show what is ready and what still needs a provider."""
    return {
        "cfdi": "pendiente de configurar con un PAC autorizado",
        "menu_qr": "pendiente de publicar (se puede exportar el menú a HTML local)",
        "whatsapp": "pendiente de configurar WhatsApp Business",
    }


def escpos_available() -> bool:
    import sys

    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        ctypes.WinDLL("winspool.drv")
    except Exception:  # noqa: BLE001
        return False
    return True
