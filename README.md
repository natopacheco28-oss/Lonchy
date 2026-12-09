# LONCHI — Tu lonchería, más fácil

Punto de venta y administración para loncherías, fondas, cocinas económicas, taquerías y comida corrida.
Funciona **sin internet**. Los datos se guardan en la computadora del negocio.

- Python 3.11+ y PySide6.
- SQLite en modo WAL, con migraciones y transacciones.
- Español de México y pesos (MXN).
- Windows 10/11.
- No se incluye EXE ni instalador.

## Instalar

```bat
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

La primera vez LONCHI pide el nombre del negocio y el PIN del dueño.
La base queda en `data/lonchi.db`. Los respaldos quedan en `backups/`.

Pruebas:

```bat
pip install -r requirements-dev.txt
pytest -q
```

## Qué está listo

| Módulo | Estado |
| --- | --- |
| Venta rápida con categorías, búsqueda, fotos, cantidades, notas y carrito | Funcional |
| Cobro: efectivo con cambio, tarjeta, transferencia, mixto, propina y ticket ESC/POS 58/80 mm | Funcional |
| Mesas: abrir, mover, unir y dividir cuentas | Funcional |
| Comandas a cocina con estados (pendiente, preparando, lista, entregada) | Funcional |
| Pedidos para llevar y a domicilio | Funcional |
| Menú del día, paquetes y platillos agotados | Funcional |
| Caja: apertura, entradas, salidas y corte con diferencia | Funcional |
| Fiado: clientes, cargos, abonos, saldos e historial | Funcional |
| Productos e insumos con inventario opcional y recetas | Funcional |
| Gastos | Funcional |
| Reportes y exportación PDF/Excel | Funcional |
| Empleados y permisos por PIN/rol | Funcional |
| Respaldos y restauración | Funcional |
| CFDI, menú QR y pedidos por WhatsApp | Puntos de extensión listos, sin proveedor. No se simulan. |

Detalles de cada módulo en [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md) y pasos de uso en
[docs/GUIA_RAPIDA.md](docs/GUIA_RAPIDA.md).

## Sin puertas traseras

- No hay contraseña maestra.
- El PIN se guarda como hash PBKDF2 con sal, nunca en texto plano.
- Ningún dato del negocio se envía a internet.
- La impresión directa usa la impresora de Windows (opcional `pywin32`). Si no está,
  el ticket se guarda en `tickets/` y se avisa al usuario.
