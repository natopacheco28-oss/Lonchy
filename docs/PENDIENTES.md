# Pendientes y límites conocidos

## Listo y probado

- Venta, cobro, cambio, propina, mixto y fiado.
- Mesas: abrir, mover, unir y dividir.
- Comandas con estados y generación ESC/POS.
- Menú del día, paquetes y agotados.
- Caja con entradas, salidas y corte.
- Clientes, saldos e historial de fiado.
- Inventario opcional con recetas y descuento al vender.
- Gastos, reportes y exportación PDF/Excel.
- Empleados con PIN y permisos por rol.
- Respaldos y restauración.

## Pendientes reales (no simulados)

1. **CFDI 4.0**: falta contratar un PAC y llenar `CfdiProvider`. Hoy la función responde
   "no configurado". No se genera ningún comprobante falso.
2. **Pedidos por WhatsApp**: falta WhatsApp Business API. El contrato existe en
   `lonchi/integrations`. No hay envío ni recepción de mensajes.
3. **Menú QR**: se puede preparar un HTML local, pero publicarlo necesita un servidor o
   una carpeta compartida. No hay publicación automática todavía.
4. **Impresión directa**: se genera ESC/POS y se guarda el archivo. El envío directo usa
   `win32print` (paquete opcional `pywin32`) y la impresora predeterminada de Windows.
   No hay selección de impresora por comanda ni cajón de dinero.
5. **Fotos de platillos**: se eligen y copian a `photos/`. No hay recorte ni cámara.
6. **División por partes iguales**: el cálculo existe en `core/sales_math.split_evenly` y
   en `OrderService.split_even`, pero la interfaz solo divide por platillos.
7. **Permisos finos**: hay tres roles. No hay permisos individuales por empleado.
8. **Multi-sucursal y nube**: fuera de alcance. Todo es local.

## Notas técnicas

- El archivo `tests/test_calculations.py` del prototipo anterior se reemplazó por las
  pruebas reales de servicios y de interfaz.
- No se generó EXE ni instalador.
- El respaldo automático corre al abrir y al cerrar la aplicación.
