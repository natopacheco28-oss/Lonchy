"""Errores con mensajes que cualquier persona entiende."""


class LonchiError(Exception):
    """Base error. The message is safe to show to the user, in Spanish."""

    default_message = "Ocurrió un problema. Intenta de nuevo."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.default_message)
        self.message = message or self.default_message


class ValidationError(LonchiError):
    default_message = "Revisa los datos: falta algo o no es correcto."


class NotFoundError(LonchiError):
    default_message = "No encontramos ese dato. Actualiza la pantalla."


class PermissionDenied(LonchiError):
    default_message = "No tienes permiso para hacer esto. Pide ayuda al dueño."


class CashClosedError(LonchiError):
    default_message = "La caja está cerrada. Ábrela antes de cobrar en efectivo."


class MoneyError(LonchiError):
    default_message = "El dinero no cuadra. Revisa el importe."


class BackupError(LonchiError):
    default_message = "No se pudo hacer el respaldo. Revisa el espacio en disco."


class IntegrationNotConfigured(LonchiError):
    default_message = "Esta función todavía no está configurada."
