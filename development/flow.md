# INSUD PHARMA — flujo de transacciones y tickets

**Estado:** propuesta para revisar juntos. El PDF del caso es la fuente de requisitos; `development/spec.md` recoge las decisiones generales del proyecto.

## 1. Entrada y evaluación de cada transacción

1. Llega una transacción desde WEB, MOBILE, POS o API. En la demo, el formulario React llama al mismo endpoint que usaría cualquiera de esos canales. Elige una empresa y un cliente que ya existen en el historial sintético; el backend comprueba que ese cliente pertenece a la empresa elegida.
2. FastAPI valida cliente, artículos, cantidades, importe, moneda, canal, país y fecha. Una petición inválida recibe un error y no se guarda como transacción aceptada.
3. La transacción válida se guarda con estado de evaluación `PENDING`. El backend reúne señales verificables a partir de datos históricos y comprueba si aparece alguna o si falta contexto suficiente.
4. Si todas las comprobaciones aplicables son negativas y el historial es suficiente, se guarda `NO_FRAUD` con fuente `RULES` y explicación de las comprobaciones; no se llama al LLM.
5. Si aparece **una o más señales**, o falta contexto suficiente, se llama una vez al LLM con las señales y la transacción. Su respuesta debe contener `FRAUD` o `NO_FRAUD` y razones referidas a señales concretas. Se valida antes de guardarla con fuente `LLM`.
6. Si el resultado es `NO_FRAUD`, no se abre ticket. El pedido sigue el flujo ordinario; el estado `RELEASED` se reserva para una alerta que una persona cierra como falsa alarma.
7. Si el LLM devuelve `FRAUD`, se guardan evaluación y ticket, y el pedido queda `HELD_FOR_REVIEW` hasta una decisión humana. El ticket nace entonces en estado `OPEN`: nunca se crea antes de recibir `FRAUD` del LLM. La alerta no es un bloqueo definitivo.
8. Si falta la clave, falla el proveedor, se agota el tiempo o la respuesta es inválida en un caso escalado, la evaluación queda `FAILED` o `PENDING_RETRY`. **Decisión confirmada por el usuario:** el pedido queda retenido y visible para reintento; no aparece como seguro ni se libera para envío. Un reintento no duplica transacción, evaluación ni ticket.

**Regla de idempotencia:** cada entrada aceptada tiene un identificador externo o clave de idempotencia. Repetir la misma petición devuelve el mismo resultado persistido; si aún se evalúa, devuelve su estado. Una restricción de base de datos impide crear dos tickets para la misma evaluación.

## 2. Estado del ticket y del pedido

El ticket separa tres datos: `status` (etapa), `current_department` (quién debe actuar) y `current_assignee` (persona concreta, si alguien lo ha tomado). También conserva `fraud_owner`, el analista que puede recibirlo de vuelta. La decisión final se guarda aparte como `CONFIRMED_FRAUD` o `FALSE_ALARM`.

| Estado del ticket | Quién lo tiene | Qué puede ocurrir |
| --- | --- | --- |
| `OPEN` | Cola de Fraud Operations, sin analista asignado | Un analista lo toma. |
| `IN_REVIEW` | Analista de Fraud Operations | Puede resolverlo o derivarlo con una pregunta. |
| `WAITING_ON_DEPARTMENT` | Cola o agente del departamento consultado | Puede tomar la consulta, registrar respuesta y devolver el ticket o pasarlo a otro departamento con una nueva pregunta. |
| `RESOLVED` | Nadie tiene una acción pendiente | Solo lectura; se conserva decisión y fecha. |

| Resultado final | Estado del pedido | Significado |
| --- | --- | --- |
| `CONFIRMED_FRAUD` | `BLOCKED` | Una persona confirma el fraude y el pedido no debe enviarse. |
| `FALSE_ALARM` | `RELEASED` | Una persona concluye que la alerta era incorrecta y libera el pedido. |

Para un `NO_FRAUD` no hay ticket. Para una evaluación fallida tampoco hay ticket de fraude, porque el LLM no emitió `FRAUD`; la transacción queda visible en una lista de evaluaciones pendientes o fallidas para reintento.

## 3. Transiciones permitidas

| Acción | Estado previo | Actor autorizado | Estado posterior | Registro obligatorio |
| --- | --- | --- | --- | --- |
| Crear ticket por alerta | Ninguno | Sistema, tras `FRAUD` válido | `OPEN` | Evaluación, fecha y evento `CREATED`. |
| Tomar ticket | `OPEN` | Revisor de Fraud Operations o admin | `IN_REVIEW` | Persona y fecha (`CLAIMED`). |
| Derivar con pregunta | `IN_REVIEW` | Analista asignado o admin | `WAITING_ON_DEPARTMENT` | Pregunta, destino, autor y fecha (`REFERRED`). |
| Tomar consulta | `WAITING_ON_DEPARTMENT` sin agente | Revisor del departamento actual o admin | `WAITING_ON_DEPARTMENT` con agente | Persona y fecha (`CLAIMED_REQUEST`). |
| Responder y devolver | `WAITING_ON_DEPARTMENT` | Agente asignado del departamento actual o admin | `IN_REVIEW` con el analista de Fraud Operations | Respuesta, autor y fecha (`ANSWERED`, `RETURNED`). |
| Responder y pasar a otro departamento | `WAITING_ON_DEPARTMENT` | Agente asignado del departamento actual o admin | `WAITING_ON_DEPARTMENT` en nuevo destino | Respuesta, nueva pregunta, destino, autor y fecha (`ANSWERED`, `REFERRED`). |
| Resolver como fraude | `IN_REVIEW` | Analista asignado de Fraud Operations o admin | `RESOLVED` | Justificación, fecha, `CONFIRMED_FRAUD` y pedido `BLOCKED`. |
| Resolver como falsa alarma | `IN_REVIEW` | Analista asignado de Fraud Operations o admin | `RESOLVED` | Justificación, fecha, `FALSE_ALARM` y pedido `RELEASED`. |

No se puede resolver un ticket que está esperando una respuesta de otro departamento, ni modificar uno resuelto. Si dos personas intentan actuar a la vez, la base de datos debe aceptar una transición y rechazar la otra de forma clara. Cada acción y su evento de historial se guardan juntos en una transacción de PostgreSQL.

## 4. Permisos

- `READER`: consulta transacciones, evaluaciones, tickets e indicadores; no cambia datos.
- `REVIEWER` de Fraud Operations: toma tickets de su cola, deriva los suyos y toma la decisión final de los suyos.
- `REVIEWER` de Customer Care o Compliance: toma consultas de su departamento, responde y devuelve o deriva; no toma la decisión final de bloqueo o liberación.
- `ADMIN`: puede realizar todas las acciones y resolver incidencias de asignación. Todas sus acciones quedan en el historial.

El backend comprueba rol, departamento, estado y asignación en cada acción. La interfaz solo muestra las acciones disponibles para facilitar el trabajo, pero no es la barrera de seguridad.

## 5. Datos que se guardan

- `fraud_evaluations`: transacción, resultado, estado de evaluación, señales, explicación, fecha, versión del prompt o lógica y error técnico si lo hubo.
- `tickets`: evaluación, estado, departamento actual, agente actual, analista propietario, decisión y fechas.
- `ticket_requests`: pregunta, departamento origen y destino, respuesta, autor y fechas de cada derivación.
- `ticket_events`: evento inmutable con ticket, actor, acción, fecha y comentario.
- `transactions`: estado operativo del pedido, además de las columnas originales del PDF. Se puede añadir esa columna sin renombrar ni quitar ninguna existente.

El esquema concreto debe evitar contradicciones entre estado, responsable y decisión mediante restricciones y operaciones atómicas.

## 6. Caso demostrable del PDF

1. El cliente habitual de Madrid crea un pedido de 9.400 EUR desde otro país y con categorías que no había comprado.
2. Las señales se calculan y el LLM devuelve `FRAUD` con esos hechos. Se abre un ticket `OPEN`; el pedido queda `HELD_FOR_REVIEW`.
3. El analista lo toma (`IN_REVIEW`) y pregunta a Customer Care si el cliente reconoce el pedido (`WAITING_ON_DEPARTMENT`).
4. Customer Care registra que el cliente no lo reconoce y lo devuelve al analista (`IN_REVIEW`).
5. El analista confirma el fraude (`RESOLVED`); el pedido pasa a `BLOCKED`.
6. El panel suma una transacción señalada, 9.400 EUR bloqueados y un ticket resuelto dentro del día.

## 7. Decisiones por confirmar

1. **Retención del ticket:** confirmar si el pedido con ticket `OPEN`, `IN_REVIEW` o `WAITING_ON_DEPARTMENT` también queda retenido hasta la decisión humana. La retención ante fallo técnico del LLM ya está confirmada.
2. **Derivación sucesiva:** el PDF permite pasar el ticket «de vuelta o a otro departamento»; esta propuesta lo implementa como respuesta más nueva pregunta.
3. **Identidad local:** falta decidir cómo se inicia sesión o se representa a los usuarios de demostración sin SSO.
