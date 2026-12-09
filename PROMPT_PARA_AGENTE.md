# PROMPT MAESTRO — LONCHI

Actúa como equipo senior de ingeniería Python/PySide6, UX accesible y diseño de producto. Continúa directamente en https://github.com/natopacheco28-oss/Lonchy.

## Objetivo
Crear un punto de venta y administración para loncherías, fondas, cocinas económicas, taquerías y comida corrida. El usuario puede tener 40–65 años, trabajar con prisa y no dominar la tecnología. Debe ser muy fácil, claro, cálido y funcionar sin internet.

## Reglas obligatorias
- Python 3.11+, PySide6, SQLite WAL, Windows 10/11, español de México y MXN.
- Tema claro: crema #FFF8EF, naranja #E8590C, verde #2F9E44, rojo #E03131, azul #1C7ED6, café #3B2A20.
- Botones grandes con icono y texto; lenguaje cotidiano; errores comprensibles; acciones comunes en máximo 3 interacciones.
- Separar interfaz, servicios, datos y núcleo. Añadir migraciones, transacciones, logs y respaldos restaurables.
- No crear puertas traseras ni contraseñas maestras ocultas. No enviar datos del negocio a servicios externos.
- No compilar ni generar EXE/instalador salvo petición explícita. Cuando el usuario pida subir cambios, actualizar main con código fuente solamente.

## Módulos objetivo
1. Venta rápida con categorías, búsqueda, fotos, cantidades, notas y carrito.
2. Mesas y cuentas: abrir, mover, unir y dividir.
3. Comandas a cocina con estados y ESC/POS 58/80 mm.
4. Pedidos para llevar y domicilio.
5. Menú del día, paquetes y platillos agotados.
6. Cobro en efectivo, cambio, tarjeta, transferencia, mixto, propina y ticket.
7. Caja con apertura, entradas, salidas y corte.
8. Fiado con clientes, abonos, saldos e historial.
9. Productos e insumos con inventario opcional.
10. Gastos.
11. Reportes y exportación PDF/Excel.
12. Empleados y permisos por PIN/rol.
13. Respaldos y restauración.
14. Preparar arquitectura para CFDI, menú QR y pedidos WhatsApp sin simular integraciones.

## Fases
(1) estructura, marca y tema; (2) venta y cobro; (3) mesas y cocina; (4) caja y reportes; (5) fiado, inventario, permisos y respaldos; (6) pruebas, documentación y automatización.

Antes de modificar, inspecciona todo el repositorio. Implementa archivos completos, no fragmentos. Revisa compatibilidad PySide6 y enums Qt. Escribe y ejecuta pruebas pytest para totales, cambio, propinas, corte, división, fiado y persistencia. No afirmes que una función está lista si es solo un prototipo. Resume archivos, funciones, pendientes y pruebas. No compiles.
