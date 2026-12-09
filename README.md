# LONCHI — Tu lonchería, más fácil

Punto de venta local para loncherías y fondas. Python 3.11+, PySide6 y SQLite WAL. Tema claro y español de México.

## Instalar
1. Instala Python 3.11+ y activa Add Python to PATH.
2. En la carpeta del proyecto: `py -m venv .venv`
3. Activa: `.venv\\Scripts\\activate`
4. `pip install -r requirements.txt`
5. `python main.py`

La base se crea en `data/lonchi.db`; al cerrar se genera una copia en `backups/`. No se incluye EXE ni instalador.

## Módulos incluidos en esta primera base
Venta rápida, cobro, platillos, estados de mesas, caja básica, gastos, fiado básico y resumen diario. Cocina ESC/POS, comandas, pedidos, menú del día, inventario, abonos, permisos y exportaciones requieren fases posteriores; no se consideran implementados todavía.
