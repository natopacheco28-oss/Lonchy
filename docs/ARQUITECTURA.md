# Arquitectura de LONCHI

## Capas

```
main.py                     arranque
lonchi/
  app.py                    QApplication, tema, PIN y ventana
  core/                     reglas puras: dinero, totales, corte, modelos, errores, rutas
    money.py                centavos, formato MXN, lectura de importes
    sales_math.py           totales, cambio, propina, división, corte esperado
    models.py               roles, permisos, tipos de pedido y pago
    errors.py               errores con mensaje para el usuario
    config.py               carpetas de datos, logs, respaldos, tickets, fotos, exportaciones
    logging_setup.py        log rotativo en logs/lonchi.log
  data/                     todo el SQL
    db.py                   conexión, WAL, transacciones anidadas, respaldo en caliente
    migrations.py           migraciones numeradas con PRAGMA user_version
    repos.py                productos, mesas, pedidos, pagos, caja, fiado, inventario, empleados
  services/                 reglas de negocio
    catalog.py              platillos, paquetes, menú del día, agotados
    orders.py               cuentas, mesas, unir, dividir, comandas
    payments.py             cobro atómico con propina, cambio y fiado
    cash.py                 apertura, movimientos, corte
    credit.py               fiado y abonos
    inventory.py            insumos, recetas y descuento al vender
    expenses.py             gastos
    reports.py              resumen por día y rango
    export.py               XLSX (zip + XML) y PDF (QPdfWriter)
    printing.py             texto y bytes ESC/POS 58/80 mm
    backup.py               respaldo ZIP y restauración verificada
    auth.py                 PIN PBKDF2, roles y permisos
    context.py              une rutas, base y servicios
  integrations/             contratos para CFDI, WhatsApp y menú QR (sin simular)
  ui/                       PySide6
    theme.py                colores y QSS
    widgets.py              tarjetas, tablas y botones grandes
    dialogs.py              cobro, PIN, primeros pasos, platillos, empleados, clientes
    account.py              panel de cuenta reutilizable
    main_window.py          navegación por permisos
    pages/                  venta, mesas, cocina, pedidos, menú, caja, fiado,
                            inventario, gastos, reportes, empleados, respaldos, ayuda
```

Reglas:

- La interfaz no escribe SQL ni calcula dinero.
- Los servicios no conocen widgets.
- El SQL vive solo en `data/repos.py`.
- Las reglas de dinero viven en `core/` y se prueban sin base de datos.

## Datos y dinero

- Todo el dinero se guarda en **centavos enteros**. Nunca hay `float` en la base.
- Cada operación de escritura usa una transacción `BEGIN IMMEDIATE`.
- Las transacciones se pueden anidar: un cobro, sus pagos, el fiado y el inventario
  se confirman juntos o se revierten juntos.
- `PRAGMA journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout=8000`.

## Base de datos (versión 2)

Tablas: `settings`, `staff`, `products`, `package_items`, `daily_menu`, `dining_tables`,
`orders`, `order_items`, `payments`, `cash_sessions`, `cash_movements`, `expenses`,
`customers`, `credit_entries`, `inventory_items`, `product_ingredients`,
`inventory_movements`.

Migraciones: `lonchi/data/migrations.py` se aplican en orden y quedan registradas en
`PRAGMA user_version`. Para cambiar el esquema se agrega una migración nueva; no se
modifica una ya publicada.

## Reglas de negocio

- Venta: subtotal = suma de `cantidad × precio`. Total = subtotal + propina.
- El menú del día cambia el precio de venta solo para ese día.
- Un platillo agotado no se puede vender, aunque siga activo.
- Efectivo exige caja abierta. Cambio = recibido − efectivo aplicado.
- Pago mixto: la suma de los pagos debe ser exactamente el total.
- Fiado exige cliente registrado; crea un cargo y actualiza el saldo.
- La propina se guarda en el pago en efectivo, si lo hay; si no, en el pago con tarjeta.
- Corte esperado = fondo inicial + ventas en efectivo + propinas en efectivo +
  entradas − salidas.
- Inventario: al cobrar se descuentan las cantidades de la receta. Es opcional.

## Respaldos

- Al abrir y al cerrar la aplicación se crea un respaldo automático (máximo uno cada 6–12 horas).
- El respaldo es un ZIP con `lonchi.db` copiado en caliente (`sqlite3.backup`) y `info.json`.
- Al restaurar se valida `PRAGMA integrity_check`, se verifica que sea una base de LONCHI
  y se guarda una copia de seguridad de la base actual antes de reemplazarla.
- Después de restaurar hay que cerrar y abrir la aplicación.

## Extensiones pendientes de proveedor

`lonchi/integrations/__init__.py` define los contratos `CfdiProvider`,
`WhatsAppOrderChannel` y `QrMenuPublisher`. Hoy responden
`IntegrationNotConfigured`. No hay llamadas de red ni datos simulados.
