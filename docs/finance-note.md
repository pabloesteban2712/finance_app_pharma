# Nota para Finanzas

La plataforma controla pedidos con posible fraude antes de enviarlos. Compara cada transacción con el historial del cliente y de su empresa, y pide una evaluación al agente LLM.

Una alerta no confirma fraude. El pedido queda retenido hasta que una persona decide.

## Qué significa cada importe

Imaginemos que entran tres pedidos:

- Pedido A: 300 €.
- Pedido B: 300 €.
- Pedido C: 1.500 €.

El agente considera normales A y B, pero detecta una señal en C. En ese momento C queda **retenido**: el dashboard muestra 1.500 € retenidos y 600 € liberados.

Después, el analista revisa C:

- Si confirma el fraude, C pasa a **bloqueado**. Resultado: 1.500 € bloqueados y 600 € liberados.
- Si confirma que es legítimo, C pasa a **liberado**. Resultado: 2.100 € liberados y 0 € bloqueados.

Retenido significa “pendiente de decisión”; bloqueado significa “rechazado”; liberado significa “autorizado para continuar”.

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
