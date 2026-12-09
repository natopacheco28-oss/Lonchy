# Guía rápida de LONCHI

## Primer día

1. Abre LONCHI y escribe el nombre de tu negocio y tu PIN de dueño.
2. Ve a **Empleados y ajustes** y pon los datos del ticket: dirección, teléfono y mensaje.
3. Elige el ancho de la impresora: 58 mm o 80 mm.
4. Ve a **Caja** y toca **Abrir caja**. Escribe con cuánto dinero empiezas.

## Cobrar

1. Toca los platillos. Se van a la cuenta de la derecha.
2. Toca un platillo de la cuenta y usa **+ 1**, **− 1**, **Nota** o **Quitar**.
3. Toca **✓ COBRAR**.
4. Elige cómo paga: efectivo, tarjeta, transferencia, mixto o fiado.
5. Si es efectivo, toca **Exacto** o escribe cuánto te dio. LONCHI muestra el cambio.
6. Si quieres propina, toca 10 %, 15 % u **Otra**.
7. Confirma. El ticket se guarda en la carpeta `tickets/`.

## Mesas

- Toca una mesa libre y agrega platillos.
- **↔ Mover mesa**: cambia la cuenta de mesa.
- **➕ Unir cuentas**: pasa todo a otra cuenta abierta.
- **✂ Dividir cuenta**: elige platillos y se van a una cuenta nueva.
- Al cobrar, la mesa queda libre sola.

## Cocina

- En la cuenta toca **👨‍🍳 Mandar a cocina**. Se guarda la comanda.
- En **Cocina** cada platillo tiene un botón: pendiente → preparando → lista → entregada.
- **🖨 Comanda** vuelve a guardar el archivo de la comanda.

## Pedidos

- **🥡 Para llevar**: cuenta nueva sin mesa.
- **🛵 A domicilio**: pide nombre, teléfono y dirección.
- Los pedidos abiertos aparecen en la lista. Ábrelos para agregar platillos o cobrar.

## Menú del día y agotados

- **Platillos y menú** → **Menú del día**: elige platillo, precio de hoy y toca
  **Poner en el menú de hoy**. Ese precio se usa al vender.
- **🚫 Agotado / disponible** cambia la disponibilidad de un platillo al momento.

## Fiado

1. En el cobro elige **Fiado** y el cliente (o créalo ahí mismo).
2. En **Fiado** toca al cliente y registra **abonos**.
3. **📜 Historial** muestra cargos y abonos.

## Caja y corte

- **＋ Entrada de dinero** y **− Salida de dinero** piden importe y motivo.
- **🧾 Hacer corte**: cuenta el efectivo, escríbelo y LONCHI muestra si falta o sobra.
- Los cortes anteriores quedan guardados.

## Reportes

- Elige fechas o usa **Hoy**, **Últimos 7 días**, **Este mes**.
- **📄 Exportar PDF** y **📊 Exportar Excel** guardan el archivo en la carpeta que elijas.

## Respaldos

- **💾 Hacer respaldo ahora** crea un archivo ZIP en `backups/`.
- Copia ese archivo a una memoria USB de vez en cuando.
- **♻ Restaurar seleccionado** regresa a los datos de ese respaldo. Después cierra y abre LONCHI.

## Si olvidé mi PIN

No hay contraseña maestra. El dueño puede cambiar el PIN de cualquier empleado desde
**Empleados y ajustes**. Si nadie puede entrar, restaura un respaldo anterior.

## Si la impresora no imprime

LONCHI guarda el ticket como archivo. Para mandarlo directo a la impresora, instala
`pywin32` en el mismo Python de LONCHI y marca la casilla de impresión al cobrar.
