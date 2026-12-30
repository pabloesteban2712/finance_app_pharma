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

Si se implementan, separar **rol** de **departamento**: el rol define permisos y el departamento identifica dónde espera el ticket. La demo tiene un único revisor, que puede trabajar consultas de cualquier departamento; la resolución final solo ocurre cuando el ticket vuelve a Fraud Operations. Comprobar permisos en el backend.

## Interpretaciones iniciales

- `FRAUD` significa alerta que requiere revisión; no equivale por sí solo a fraude confirmado.
- Mientras un ticket esté abierto, la transacción estará marcada como pendiente de decisión. El bloqueo o la liberación definitivos se registran al resolver el ticket.
- «Falsa alarma» significa un ticket originado por `FRAUD` que una persona cierra liberando la transacción.
- El PDF dice que se proporcionan datos de ejemplo, pero el archivo recibido no los contiene ni tiene adjuntos incrustados. Si no se recibe otro fichero, crear datos de demostración reproducibles y explicarlo en el README.
- Para esta demo, generar exactamente 1000 transacciones históricas sintéticas con empresas, clientes y productos existentes. La carga histórica prepara patrones; no entra por el endpoint de pedidos nuevos ni invoca el LLM. Los pedidos de prueba deben pertenecer a una empresa y un cliente de ese conjunto.
- Las cifras monetarias deben conservar la moneda. Si un panel agrega varias monedas, debe separarlas o documentar una conversión; no sumarlas sin más.

## Arquitectura y organización

Usar dos microservicios FastAPI reales, una aplicación React y PostgreSQL. `screening` recibe pedidos, calcula señales y evalúa; `cases` gestiona tickets, decisiones e indicadores. Ambos se ejecutan como procesos independientes y se comunican por HTTP para crear tickets. En esta primera versión comparten una base PostgreSQL para conservar claves foráneas y simplificar el arranque; documentar el acoplamiento y cómo separar la propiedad de datos más adelante. Mantener pocos archivos con responsabilidades claras.

En el backend, las rutas reciben y validan datos de HTTP, llaman a servicios y traducen resultados a respuestas. Los servicios aplican reglas de evaluación, tickets y permisos. La capa de persistencia ejecuta consultas y transacciones de base de datos. PostgreSQL protege claves, unicidad y relaciones. No esconder reglas importantes en controladores extensos ni en consultas difíciles de seguir.

En el frontend, agrupar el código por tareas visibles para el usuario: transacciones, cola de tickets, detalle y resolución, y paneles. Los componentes deben representar estados y acciones concretas. Mostrar carga, vacío y error cuando afecten a un flujo principal.

La demo incluirá un cuarto perfil, Cliente, para enviar pedidos como cliente de una empresa existente. Debe permitir preparar casos normales y casos con una sola señal de riesgo para verificar la regla de llamada al LLM. Los permisos de Lector, Revisor y Administrador se aplican a la plataforma interna; el envío de pedidos representa una acción externa. El Administrador también puede crear un pedido para probar el recorrido completo.

La selección del perfil ocurre en una pantalla de acceso previa. Dentro de la aplicación se muestra el perfil activo y un botón para cerrar sesión; cambiar de perfil requiere volver a entrar. Esta selección de demostración persiste durante la sesión de la pestaña y no equivale a autenticación real.

Mantener explícito el contrato entre frontend y backend: rutas, cuerpos, respuestas, errores y estados posibles. Documentarlo en OpenAPI generado por FastAPI y mantener el README alineado con el comportamiento real.

## Estilo de código

- Funciones con nombres específicos y pasos visibles de arriba abajo. Priorizar código legible frente a trucos o cadenas densas de transformaciones.
- Una responsabilidad reconocible por función o módulo, sin fragmentar operaciones sencillas en envoltorios vacíos.
- El código debe entenderse por sus nombres y su estructura, sin comentarios que expliquen pasos evidentes.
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

## Estructura implementada

Hay dos microservicios FastAPI independientes, una aplicación React y una base PostgreSQL compartida. `screening` recibe pedidos, calcula señales, invoca Vercel AI Gateway cuando corresponde y guarda evaluaciones. `cases` gestiona tickets, permisos, decisiones humanas e indicadores. `screening` llama a `cases` por HTTP para crear un ticket después de una evaluación `FRAUD`. La creación es idempotente por transacción. Si esa llamada falla, la evaluación y la retención permanecen guardadas; existe un reintento explícito de sincronización, pero no un trabajador automático.

El `main.py` de la raíz es la entrada de Vercel: la variable `INSUD_SERVICE` selecciona qué aplicación FastAPI arranca en cada proyecto. No actúa como gateway entre servicios. Para desarrollo local, cada servicio se inicia por separado desde la raíz del repositorio.

| Ruta | Responsabilidad |
| --- | --- |
| `backend/schema.sql` y `backend/seed.py` | Esquema y carga reproducible de historial. |
| `backend/screening/main.py` | Rutas HTTP de pedidos y evaluaciones. |
| `backend/screening/models.py` | Contratos de entrada Pydantic para pedidos. |
| `backend/screening/logic.py` | Señales verificables basadas en historial. |
| `backend/screening/gateway.py` | Contrato del LLM, llamada externa y validación de respuesta. |
| `backend/screening/database.py` | Persistencia de pedidos y evaluaciones. |
| `backend/cases/main.py` | Rutas HTTP de tickets e indicadores. |
| `backend/cases/models.py` | Contratos de entrada Pydantic para tickets. |
| `backend/cases/workflow.py` | Transiciones y permisos. |
| `backend/cases/database.py` | Persistencia de tickets y consultas de indicadores. |
| `backend/tests/` | Pruebas pytest. |
| `frontend/src/pages/` | Acceso, formulario, transacciones, tickets e indicadores. |
| `frontend/src/components/` | Componentes reutilizados. |
| `frontend/src/styles/` | Estilos de base y de cada página. |

En Vercel hay tres proyectos del mismo repositorio: `insud-web`, `insud-screening` e `insud-cases`. Los dos backend usan la misma base PostgreSQL de Neon. El frontend consume ambas APIs. Las URL, variables y órdenes de arranque están en el README.

## Entrada, evaluación y estados del pedido

1. El formulario envía una transacción desde WEB, MOBILE, POS o API con empresa, cliente y productos existentes. El backend comprueba que el cliente pertenece a la empresa y calcula el importe desde los artículos; una entrada inválida se rechaza.
2. El pedido válido se guarda con evaluación `PENDING`. El backend compara país, dispositivo, importe, categorías, frecuencia y perfil del cliente con el historial anterior al pedido. Un país o empresa conocidos por sí solos no bastan para declarar seguro un pedido.
3. Sin señales y con contexto suficiente, registra `NO_FRAUD` con fuente `RULES` y explicación. Una sola señal o contexto insuficiente envía el caso al LLM.
4. El backend valida que la salida del LLM contenga `FRAUD` o `NO_FRAUD`, una explicación y códigos de señales existentes. Un `NO_FRAUD` sigue el flujo ordinario sin ticket.
5. Un `FRAUD` retiene el pedido como `HELD_FOR_REVIEW` y abre un ticket `OPEN`. La alerta no es un bloqueo definitivo.
6. Si falta la clave, falla la llamada o la respuesta no es válida, el pedido queda retenido con evaluación `PENDING_RETRY`; se muestra para reintento y no se abre ticket de fraude.

Cada pedido nuevo lleva un identificador externo. Repetir la misma petición devuelve el mismo pedido; reutilizar el identificador con otro contenido se rechaza. La base impide duplicar evaluaciones y tickets. Los cambios de ticket y las consultas de indicadores no llaman al LLM.

| Evaluación o resolución | Estado del pedido | Significado |
| --- | --- | --- |
| `NO_FRAUD` | Flujo ordinario | No se abre ticket. |
| `FRAUD` con ticket abierto | `HELD_FOR_REVIEW` | Espera una decisión humana. |
| `PENDING_RETRY` | `HELD_FOR_REVIEW` | Espera un nuevo intento de evaluación. |
| `CONFIRMED_FRAUD` | `BLOCKED` | Una persona confirma el fraude. |
| `FALSE_ALARM` | `RELEASED` | Una persona libera el pedido tras revisar la alerta. |

## Máquina de estados y permisos de tickets

El ticket separa `status` (etapa), `current_department` (equipo responsable), `current_assignee_id` (persona asignada) y `fraud_owner_id` (analista que lo recibe de vuelta). Guarda la resolución final por separado. Todas las transiciones comprueban estado, rol, departamento y asignación en el backend. Las escrituras del ticket, pedido e historial se ejecutan en una transacción PostgreSQL.

| Acción | Estado previo | Actor autorizado | Estado posterior | Registro |
| --- | --- | --- | --- | --- |
| Crear ticket por alerta | Sin ticket | Sistema, tras `FRAUD` válido | `OPEN` | Evaluación y evento `CREATED`. |
| Tomar ticket | `OPEN` | Revisor o admin | `IN_REVIEW` | Asignación y evento `CLAIMED`. |
| Derivar con pregunta | `IN_REVIEW` | Analista asignado o admin | `WAITING_ON_DEPARTMENT` | Destino, pregunta y `REFERRED`. |
| Tomar consulta | `WAITING_ON_DEPARTMENT` sin agente | Revisor o admin | `WAITING_ON_DEPARTMENT` con agente | Asignación y `CLAIMED_REQUEST`. |
| Responder y devolver | `WAITING_ON_DEPARTMENT` | Agente asignado o admin | `IN_REVIEW` | Respuesta, `ANSWERED` y `RETURNED`. |
| Responder y pasar a otro equipo | `WAITING_ON_DEPARTMENT` | Agente asignado o admin | `WAITING_ON_DEPARTMENT` en nuevo destino | Respuesta, nueva pregunta, `ANSWERED` y `REFERRED`. |
| Confirmar fraude | `IN_REVIEW` en Fraude | Revisor asignado o admin | `RESOLVED` | Nota, `CONFIRMED_FRAUD` y pedido `BLOCKED`. |
| Cerrar falsa alarma | `IN_REVIEW` en Fraude | Revisor asignado o admin | `RESOLVED` | Nota, `FALSE_ALARM` y pedido `RELEASED`. |

Un ticket resuelto es de solo lectura y no se puede resolver uno pendiente de respuesta. Si dos personas intentan actuar a la vez, se debe aceptar una transición y rechazar la otra. `CLIENT` crea pedidos sin acceder a la plataforma interna. `READER` solo consulta. `REVIEWER` trabaja tickets de cualquier departamento, pero solo resuelve los que tiene asignados cuando están en revisión de Fraude. `ADMIN` puede realizar cualquier transición válida, crear pedidos, reintentar evaluaciones y sincronizar tickets pendientes. La interfaz muestra cuatro perfiles en el acceso; ambos backend imponen los permisos para las escrituras. La selección de perfil no constituye autenticación real.

## Datos sintéticos y escenarios de prueba

El seed genera 10 empresas, 50 clientes, 40 productos y exactamente 1000 transacciones históricas con sus artículos. Es repetible y no duplica filas. El historial es anterior a los pedidos de la demo y tiene clientes con distintos países, dispositivos, categorías, importes y frecuencia. Los importes se calculan como cantidad por precio. Las transacciones históricas no pasan por el endpoint de pedidos nuevos ni invocan el LLM. La vista `live_transaction_facts` las excluye de los indicadores operativos.

Los patrones habituales se calculan con historial anterior al pedido; las alertas nuevas no deben contaminar esa referencia. La señal de ráfaga sí considera intentos recientes en vivo. `industry_categories` define categorías de referencia para cada sector.

El formulario permite editar empresa, cliente, artículos, cantidades, canal, método de pago, país y dispositivo. Los escenarios siguientes se preparan editando los campos manualmente:

| Escenario | Cambio principal | Comprobación |
| --- | --- | --- |
| Habitual | País, dispositivo, importe y productos conocidos | Cero señales y `NO_FRAUD` por reglas. |
| País nuevo | País nunca usado por el cliente | Una señal envía al LLM. |
| Dispositivo nuevo | Identificador nunca usado | Una señal envía al LLM. |
| Categoría nueva | Producto fuera del historial | Una señal envía al LLM. |
| Cliente reciente | Pedido alto por transferencia | Señal contextual y llamada al LLM. |

Recorrido de demostración: un pedido habitual de 300 EUR termina en `NO_FRAUD` sin ticket. Después, un pedido del mismo cliente desde un país nuevo activa una señal; con el LLM simulado devuelve `FRAUD` y abre un ticket. Un analista de Fraud Operations lo toma, consulta a Customer Care, recibe que el cliente no reconoce el pedido y confirma el fraude. El pedido queda `BLOCKED`; el panel incluye el importe y el ticket resuelto. La respuesta del LLM real puede variar.

## Persistencia, indicadores y pruebas

Además de las cinco tablas originales, `fraud_evaluations` guarda estado, resultado, señales, fuente, explicación, versiones y error técnico; `tickets` guarda propiedad y resolución; `ticket_requests` guarda preguntas y respuestas; `ticket_events` conserva autor, acción, fecha y comentario. Las claves foráneas, restricciones, índices y consultas parametrizadas protegen la integridad.

La vista `live_transaction_facts` sirve como base común para volumen, importe y porcentaje señalado por día, país, canal, empresa y cliente. Los desgloses por categoría y producto unen esa vista a los artículos. Los tickets aportan cifras de abiertos por departamento, tiempo de resolución y falsas alarmas. No se suman monedas diferentes sin separarlas o convertirlas de forma documentada.

Las pruebas automáticas deben comprobar seed e idempotencia, relación cliente empresa, señales individuales, regla de una sola señal, contrato y fallo del LLM, permisos y transiciones, historial, importes y cifras principales. La prueba de integración usa PostgreSQL y un LLM simulado para ser repetible: crea un pedido habitual, una alerta, un ticket, una derivación, una respuesta y una resolución. La compilación de Vite verifica el frontend. La integración con el proveedor real se comprueba por separado cuando hay clave y red.

## Límites de esta versión

- PostgreSQL compartido conserva claves foráneas, pero acopla los servicios. Separar las bases requeriría eventos, proyecciones y contratos de datos entre servicios.
- No hay reintento automático de `screening` hacia `cases`; el reintento explícito mantiene retenido el pedido mientras no se sincronice.
- La pantalla de acceso selecciona perfiles de demostración, sin autenticar personas. Para producción harían falta autenticación y sesiones verificadas por el servidor, además de observabilidad y controles operativos.
- Los datos sintéticos no calibran umbrales ni permiten medir tasas reales de falsos negativos.
- La política híbrida pasa cada pedido nuevo por el evaluador, pero solo llama al LLM cuando aparece una señal o falta contexto. Esta interpretación y su posible riesgo de falsos negativos deben explicarse en la defensa.
