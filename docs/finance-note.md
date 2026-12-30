# Nota para Finanzas

La plataforma controla pedidos con posible fraude antes de enviarlos. Compara cada transacción con el historial del cliente y de su empresa, y pide una evaluación al agente LLM.

Una alerta no confirma fraude. El pedido queda retenido hasta que una persona decide.

## Qué significa cada importe

- **Retenido:** pendiente de decisión. Ejemplo: hay 2 pedidos de 300 € y 1 de 1.500 €; el dashboard muestra 1.500 € retenidos mientras se revisan.
- **Bloqueado:** pedido rechazado tras confirmar fraude. Si se confirma el pedido de 1.500 €, pasa a bloqueado.
- **Liberado:** pedido autorizado para continuar. Si el analista determina que el pedido es legítimo, esos 1.500 € pasan a liberados.

Estas cifras no son cobros, pérdidas ni ahorros contables. Para eso harían falta datos de facturación, entrega, cobro e impago.

## Qué debe vigilar Finanzas

- Volumen e importe de pedidos señalados.
- Tickets pendientes y antigüedad.
- Tiempo medio de resolución y porcentaje resuelto en 24 horas.
- Falsas alarmas.
- Concentración por empresa, cliente, país o producto.

Por ejemplo, 10.000 € retenidos durante 2 horas no tienen el mismo impacto operativo que 10.000 € retenidos durante 3 días. Muchas falsas alarmas también pueden retrasar ventas legítimas.

## Límites

Un fraude puede parecer normal y no activar señales. El LLM también puede equivocarse. Si el proveedor falla, el pedido queda retenido para reintento.

Los datos de la demo son sintéticos. Sirven para probar el circuito, pero no permiten estimar pérdidas, ahorro o precisión real. Para medir el impacto harían falta fraude confirmado, cobros, impagos, recuperaciones, margen y coste de revisión.
