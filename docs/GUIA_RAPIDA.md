# Guía rápida de LONCHI

## Primer día

1. Abre LONCHI y escribe el nombre de tu negocio, tu usuario y tu contraseña.
2. Ve a **Configuraciones** y pon el nombre del local, la dirección, el teléfono y el logo.
3. En **Impresora y ticket** elige tu impresora y el ancho del papel: 58 mm u 80 mm.
4. Ve a **Caja** y toca **Abrir caja**. Escribe con cuánto dinero empiezas.

La próxima vez puedes marcar **Recordar usuario y contraseña** para no escribirlos otra vez.

## Cobrar

1. Toca los platillos. Se van a la cuenta de la derecha.
2. Toca un platillo de la cuenta y usa **+ 1**, **− 1**, **Nota** o **Quitar**.
3. Toca **✓ COBRAR**.
4. Elige cómo paga: efectivo, tarjeta, transferencia o mixto.
5. Si es efectivo, toca **Exacto** o escribe cuánto te dio. LONCHI muestra el cambio.
6. Si quieres propina, toca 10 %, 15 % u **Otra**.
7. Confirma. El ticket se guarda en la carpeta `tickets/`.

## Mesas

- Toca una mesa libre y agrega platillos.
- **↔ Mover mesa**: cambia la cuenta de mesa.
- **➕ Unir cuentas**: pasa todo a otra cuenta abierta.
- **✂ Dividir cuenta**: elige platillos y se van a una cuenta nueva.
- Al cobrar, la mesa queda libre sola.

## Pedidos

- **🥡 Para llevar**: cuenta nueva sin mesa.
- **🛵 A domicilio**: pide nombre, teléfono y dirección.
- Los pedidos abiertos aparecen en la lista. Ábrelos para agregar platillos o cobrar.

## Menú del día y agotados

- **Platillos y menú** → **Menú del día**: elige platillo, precio de hoy y toca
  **Poner en el menú de hoy**. Ese precio se usa al vender.
- **🚫 Agotado / disponible** cambia la disponibilidad de un platillo al momento.

## Ventas del día

- **Ventas del día** muestra todo lo que ya se cobró hoy, con su hora de 12 horas.
- Toca una venta y usa **🖨 Reimprimir ticket** si alguien necesita su ticket otra vez.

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

## Si olvidé mi contraseña

Si nadie puede entrar, restaura un respaldo anterior o pide ayuda a quien instaló el sistema.

## Si la impresora no imprime

LONCHI guarda el ticket como archivo. Para mandarlo directo a la impresora, instala
`pywin32` en el mismo Python de LONCHI y marca la casilla de impresión al cobrar.
