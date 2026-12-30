# INSUD PHARMA — datos de demostración y pruebas

**Estado:** propuesta de trabajo. Se interpreta «1000» como 1000 transacciones históricas sintéticas. Estos datos preparan el contexto para evaluar pedidos nuevos; no representan pedidos reales ni resultados verificados de fraude.

## 1. Carga histórica reproducible

Crear un comando de seed que genere, de forma determinista y repetible, un conjunto pequeño de empresas, clientes y productos, más **exactamente 1000 transacciones históricas** con sus artículos. Como punto de partida: 10 empresas de varios sectores, unos 50 clientes y unos 40 productos. La cantidad exacta de entidades auxiliares puede ajustarse para que cada escenario tenga historial útil.

Las transacciones históricas deben distribuirse en fechas anteriores a la demo y reflejar patrones distintos por cliente: país habitual, dispositivos usados, frecuencia, importes y categorías frecuentes. La mayoría de clientes tendrá historial suficiente; unos pocos serán recientes y tendrán poco o ninguno. Los importes de `transactions` coincidirán con la suma de cantidad × precio de `transaction_items`, y los clientes siempre pertenecerán a una empresa existente.

La carga histórica entra por un **comando de preparación**, no por el endpoint de pedidos nuevos. Se identifica como historial sintético y no dispara 1000 llamadas al LLM. El README debe explicar esta diferencia: el requisito de evaluar cada transacción aplica a los pedidos que entran en la aplicación durante su funcionamiento; el seed solo establece el pasado usado para comparar. Repetir el comando no duplica filas. No usar datos personales reales.

Para calcular patrones habituales, usar solo el historial anterior al pedido evaluado y datos considerados aptos como referencia. Las transacciones nuevas marcadas como fraude no deben contaminar esos patrones. La señal de ráfaga sí debe observar pedidos recientes del cliente, incluidos los nuevos, para detectar varios intentos seguidos.

## 2. Pantalla de creación de pedidos

La demo tendrá una pantalla que simule a un cliente haciendo un pedido. Primero se elige una **empresa ya existente**, después uno de sus **clientes existentes** y productos del catálogo. Se pueden indicar cantidades, canal, método de pago, país y dispositivo. El importe se calcula desde los artículos para evitar pedidos incoherentes. El backend verifica de nuevo que cliente, empresa y productos sean válidos; no confía en la selección del navegador.

Al enviar el formulario, la pantalla muestra el recorrido: transacción creada, señales detectadas, fuente del resultado (`RULES` o `LLM`), `FRAUD` o `NO_FRAUD`, y enlace al ticket si se abrió uno. Si se requiere LLM y falla, muestra «pendiente de reintento» y el pedido retenido.

Para probar de forma rápida, el formulario puede ofrecer **presets editables de demo**:

| Preset | Qué cambia respecto al historial | Resultado que se comprueba |
| --- | --- | --- |
| Pedido habitual | País, dispositivo, importe y productos habituales | Cero señales; `NO_FRAUD` por reglas. |
| País nuevo | País nunca usado por ese cliente | Al menos una señal; llamada al LLM. |
| Dispositivo nuevo | Identificador nunca usado | Al menos una señal; llamada al LLM. |
| Importe inusual | Cantidades o productos que elevan el total | Al menos una señal; llamada al LLM. |
| Ráfaga | Varios pedidos del mismo cliente en pocos minutos | La secuencia activa la señal de frecuencia. |
| Categoría nueva | Producto de categoría no habitual | Al menos una señal; llamada al LLM. |
| Cliente reciente | Cliente existente pero creado hace poco, pedido alto y pago difícil de revertir | Llamada al LLM; comprobar la explicación. |

Un preset prepara campos o una secuencia; el usuario puede cambiarlos antes de enviar. Para demostrar el ticket del PDF se prepara un cliente con historial cercano a 300 EUR semanales y un pedido nuevo de 9.400 EUR desde otro país.

## 3. Qué probaremos automáticamente

1. **Seed:** exactamente 1000 transacciones históricas, referencias válidas, importes coherentes, fechas anteriores a los pedidos nuevos y repetición sin duplicados.
2. **Selección de cliente:** el formulario y la API solo aceptan clientes de empresas existentes; no se puede atribuir un cliente a otra empresa.
3. **Regla de llamada:** ninguna señal con historial suficiente produce `NO_FRAUD` por reglas; **una sola señal** o contexto insuficiente invoca el LLM. Comprobar cada señal por separado.
4. **Contrato LLM:** aceptar solo respuestas válidas, guardar señales y explicación, retener para reintento ante error y no crear tickets duplicados.
5. **Tickets:** `FRAUD` crea uno; `NO_FRAUD` no. Probar toma de propiedad, derivación, respuesta, decisión humana, historial y permisos.
6. **Cifras:** el caso de 9.400 EUR cambia una vez los importes y contadores esperados, sin sumar dos veces un reintento.
7. **Recorrido completo:** ejecutar al menos un pedido habitual y uno fraudulento por la API y comprobar sus efectos en PostgreSQL. Hacer una comprobación manual del mismo flujo en React.

Las pruebas automáticas usarán respuestas controladas del LLM para ser rápidas y repetibles. Una prueba manual separada, con la clave configurada, verificará la integración real con el proveedor. No depender del servicio externo para que toda la batería de pruebas pueda ejecutarse.

## 4. Orden de construcción

1. Esquema base, tablas adicionales y seed reproducible.
2. Consultas de patrones y reglas de señales, con pruebas sobre el historial.
3. Evaluación LLM y persistencia de resultados.
4. Flujo de tickets y decisiones.
5. Formulario de pedidos, cola y detalle de tickets, paneles.
6. Prueba completa, README y nota para Finanzas.
