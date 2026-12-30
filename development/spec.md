# INSUD PHARMA — especificación de trabajo y estilo

## Propósito

Construir una versión funcional de la plataforma descrita en `Finance Product Developer - Business Case (1).pdf`: recibir transacciones, evaluarlas para detectar posible fraude, abrir tickets cuando corresponda, resolverlos mediante personas y mostrar cifras coherentes. El PDF es la fuente de requisitos; este documento fija las decisiones de estilo y las interpretaciones de trabajo.

El plazo operativo comunicado por el usuario es el 31 de diciembre de 2026 a las 19:00, hora de Madrid. La mención de seis horas del PDF no se utilizará como límite de desarrollo sin una nueva indicación.

## Referencias de estilo

- **Código:** la claridad del proyecto Plazia es la referencia inicial. Este documento es la guía propia de este proyecto; no hay que volver a consultar Plazia en cada tarea.
- **Interfaz:** identidad visual de INSUD PHARMA mostrada en el PDF. Usar una interfaz corporativa limpia, con turquesa y azul como colores principales, grises neutros, buena legibilidad y jerarquía clara. No trasladar la paleta verde ni los componentes sociales de Plazia.
- **Contenido:** lenguaje profesional y directo. Las razones de una alerta deben nombrar datos concretos; evitar explicaciones vagas como «comportamiento sospechoso» sin evidencia.

## Requisitos fijos del caso

- Backend con Python y FastAPI; frontend con React; PostgreSQL como base de datos.
- Conservar los nombres y columnas de las cinco tablas proporcionadas: `companies`, `clients`, `products`, `transactions` y `transaction_items`. Se pueden ampliar con tablas, columnas, índices y vistas.
- Cada transacción recibe una evaluación `FRAUD` o `NO_FRAUD` con explicación verificable.
- Cada evaluación `FRAUD` abre un ticket. La decisión final de bloquear o liberar corresponde a una persona.
- Cada ticket tiene estado, responsable o departamento actual, transiciones permitidas e historial de acciones con autor y fecha.
- Debe poder demostrarse el recorrido completo desde una transacción hasta un ticket resuelto y su reflejo en los paneles.
- Entregar un sistema arrancable, repositorio Git con historial, README técnico y una nota breve para Finanzas sin jerga.
- Los roles internos de lector, revisor y administrador son un extra; no desplazan el recorrido principal.

Si se implementan, separar **rol** de **departamento**: el rol define permisos generales y el departamento define quién puede actuar sobre cada derivación. Un revisor de Atención al Cliente responde consultas; la decisión final del fraude corresponde a Fraud Operations o a un administrador. Comprobar permisos en el backend.

## Interpretaciones iniciales

- `FRAUD` significa alerta que requiere revisión; no equivale por sí solo a fraude confirmado.
- Mientras un ticket esté abierto, la transacción estará marcada como pendiente de decisión. El bloqueo o la liberación definitivos se registran al resolver el ticket.
- «Falsa alarma» significa un ticket originado por `FRAUD` que una persona cierra liberando la transacción.
- El PDF dice que se proporcionan datos de ejemplo, pero el archivo recibido no los contiene ni tiene adjuntos incrustados. Si no se recibe otro fichero, crear datos de demostración reproducibles y explicarlo en el README.
- Para esta demo, generar exactamente 1000 transacciones históricas sintéticas con empresas, clientes y productos existentes. La carga histórica prepara patrones; no entra por el endpoint de pedidos nuevos ni invoca el LLM. Los pedidos de prueba deben pertenecer a una empresa y un cliente de ese conjunto. Ver `development/demo-and-tests.md`.
- Las cifras monetarias deben conservar la moneda. Si un panel agrega varias monedas, debe separarlas o documentar una conversión; no sumarlas sin más.

## Arquitectura y organización

Usar dos microservicios FastAPI reales, una aplicación React y PostgreSQL. `screening` recibe pedidos, calcula señales y evalúa; `cases` gestiona tickets, decisiones e indicadores. Ambos se ejecutan como procesos independientes y se comunican por HTTP para crear tickets. En esta primera versión comparten una base PostgreSQL para conservar claves foráneas y simplificar el arranque; documentar el acoplamiento y cómo separar la propiedad de datos más adelante. Mantener pocos archivos con responsabilidades claras.

En el backend, las rutas reciben y validan datos de HTTP, llaman a servicios y traducen resultados a respuestas. Los servicios aplican reglas de evaluación, tickets y permisos. La capa de persistencia ejecuta consultas y transacciones de base de datos. PostgreSQL protege claves, unicidad y relaciones. No esconder reglas importantes en controladores extensos ni en consultas difíciles de seguir.

En el frontend, agrupar el código por tareas visibles para el usuario: transacciones, cola de tickets, detalle y resolución, y paneles. Los componentes deben representar estados y acciones concretas. Mostrar carga, vacío y error cuando afecten a un flujo principal.

La demo incluirá una pantalla de creación de pedidos que simule a un cliente de una empresa existente. Debe permitir preparar casos normales y casos con una sola señal de riesgo para verificar la regla de llamada al LLM.

Mantener explícito el contrato entre frontend y backend: rutas, cuerpos, respuestas, errores y estados posibles. Documentarlo en OpenAPI generado por FastAPI y mantener el README alineado con el comportamiento real.

## Estilo de código

- Funciones con nombres específicos y pasos visibles de arriba abajo. Priorizar código legible frente a trucos o cadenas densas de transformaciones.
- Una responsabilidad reconocible por función o módulo, sin fragmentar operaciones sencillas en envoltorios vacíos.
- En Python y JavaScript, usar `camelCase` para funciones y variables según la preferencia del usuario. Mantener `PascalCase` en clases y componentes. Los nombres SQL originales permanecen en `snake_case` porque forman parte del contrato del PDF; también se respetan los nombres exigidos por librerías o formatos externos.
- Declarar rutas y transiciones del ticket de forma visible. Cada transición comprueba estado actual, actor autorizado y datos necesarios antes de guardar el cambio.
- Las escrituras que cambian ticket, decisión, transacción e historial deben ser atómicas.
- Mantener consultas parametrizadas; nunca construir SQL con entrada del usuario mediante concatenación.
- Validar en el límite adecuado: formato en la API, reglas de negocio en servicios e integridad en PostgreSQL. Repetir una comprobación solo cuando cada capa aporta una garantía distinta.
- Errores consistentes, mensajes útiles y sin datos sensibles. No guardar claves ni credenciales en el repositorio.
- Evitar abstracciones, dependencias y configuración anticipadas. Justificar en el README las bibliotecas elegidas y las alternativas descartadas.
- Pruebas que verifiquen comportamiento: evaluación explicable, creación de ticket, transiciones, permisos, historial, importes y cifras principales. Evitar pruebas que solo repitan la implementación.

## Evaluación y tickets

La evaluación debe guardar el resultado, fuente de la decisión (`RULES` o `LLM`), señales utilizadas, valores observados, explicación, fecha y versión de reglas o prompt. El analista debe poder contrastar las señales con la transacción y su historial. El usuario ha decidido que el evaluador use un LLM cuando una evaluación previa del backend detecte riesgo suficiente o contexto insuficiente. Validar la salida del LLM antes de persistirla; un fallo externo no debe producir una decisión final automática. Documentar el comportamiento cuando falte la clave o falle el proveedor. Guardar la clave solo en una variable de entorno local, nunca en Git.

Cada transacción nueva y válida debe pasar por el evaluador híbrido. El backend calcula señales comprobables. Si aparece **al menos una señal de riesgo**, o faltan datos o historial suficientes para descartar el riesgo, llama al LLM. No se asignan niveles de gravedad a las señales para decidir esa llamada. Solo si todas las comprobaciones aplicables son negativas y el contexto es suficiente se registra `NO_FRAUD` con fuente `RULES` y una explicación de lo comprobado. Las condiciones concretas de cada señal deben estar nombradas, probadas y documentadas; una empresa conocida no es por sí sola motivo para omitir el LLM. Un reintento de la misma entrada no debe generar evaluaciones ni tickets duplicados. Los cambios de ticket y las consultas de paneles no invocan el LLM.

El ticket solo se abre después de un resultado `FRAUD` válido. Si el LLM no devuelve una evaluación válida, el pedido queda retenido y visible para reintento, según la decisión del usuario; no se crea un ticket de fraude ni se supone `NO_FRAUD`.

Definir la máquina de estados antes de construir la interfaz. Como mínimo, permitir: alerta abierta en Fraud Operations, toma de propiedad, derivación con pregunta a otro departamento, respuesta y devolución, y cierre humano como fraude confirmado o falsa alarma. Registrar cada cambio en un historial inmutable de acciones. Evitar tickets duplicados para la misma evaluación.

## Datos y paneles

Ampliar el esquema para evaluaciones, tickets, usuarios o actores internos, asignaciones o derivaciones, respuestas, decisiones y eventos del historial. Usar claves foráneas, restricciones e índices acordes a las consultas. Comprobar la coherencia entre `transactions.amount` y sus artículos según la interpretación documentada.

Definir una sola fórmula para cada KPI y reutilizarla: transacciones e importe por día, porcentaje señalado, importes bloqueados o liberados, tickets abiertos por departamento, tiempo de resolución y porcentaje de falsas alarmas. Ofrecer desgloses por empresa, cliente, producto o categoría, país y canal según el dato disponible. Añadir indicadores de calidad de datos y de uso por parte de los revisores en el README, aunque no todos tengan un gráfico.

## Seguridad y alcance

Aplicar validación de entradas, consultas parametrizadas, control de acciones por rol o actor, historial de decisiones y separación de secretos. No exponer datos personales innecesarios en paneles ni registros. El documento deja fuera el inicio de sesión único, el entrenamiento de modelos, las integraciones con correo o chat y el endurecimiento completo de producción; describir con honestidad qué se implementó y qué queda pendiente.

## Entrega y revisión

Priorizar un flujo completo y arrancable. El README debe explicar arranque local, arquitectura, esquema, decisiones, concesiones, pruebas y siguientes pasos. La nota para Finanzas debe decir en media página qué hace el agente, qué riesgo introduce y qué decisiones no toma. Antes de entregar, ejecutar las comprobaciones pertinentes y recorrer el caso completo en la interfaz o API.

El implementador trabaja dentro del alcance asignado. El revisor examina sus cambios de forma independiente, informa de problemas concretos y no modifica código durante la revisión. El implementador corrige los hallazgos aplicables y vuelve a comprobar el flujo afectado.
