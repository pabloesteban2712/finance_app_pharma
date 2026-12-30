# INSUD PHARMA — arquitectura de la primera versión

El PDF del caso es la fuente de requisitos. `development/spec.md` fija el estilo y `development/flow.md` define los estados. Este documento describe la estructura implementada y los límites de la primera versión.

## Qué exige el caso

| Exigencia | Cómo se demuestra |
| --- | --- |
| Evaluar cada transacción nueva | Formulario o `POST /transactions`; la evaluación queda guardada. |
| Explicar el resultado | Señales, valores, fuente `RULES` o `LLM` y explicación visible. |
| Resolver alertas mediante personas | Ticket `FRAUD`, derivación, respuesta y cierre humano. |
| Estado e historial | Departamento, persona asignada y eventos con autor y fecha. |
| Cifras coherentes | Vista SQL común para los pedidos nuevos y paneles por día, país, canal, empresa, cliente, categoría y producto. |
| Datos completos | Cinco tablas originales conservadas y tablas adicionales con claves, restricciones e índices. |
| Calidad y adopción | Indicadores propuestos en el README y pruebas de los flujos principales. |

El enunciado prioriza el modelo de datos, la arquitectura, las dependencias justificadas, el flujo y seguridad, y los KPI de calidad y adopción. También exige un sistema arrancable y un recorrido completo.

## Servicios

Hay **dos microservicios FastAPI reales**, además del frontend React y PostgreSQL. Se eligieron dos para mantener pocos procesos y responsabilidades claras:

```text
React ──HTTP──► screening ──HTTP interno──► cases
  │                │                           │
  └────HTTP────────┘                           │
                   └──────── PostgreSQL ───────┘
```

- **`screening` (puerto 8000):** catálogo, recepción de pedidos, cálculo de señales, llamada a Vercel AI Gateway y evaluaciones. Es dueño de las cinco tablas base ampliadas y de `fraud_evaluations`.
- **`cases` (puerto 8001):** tickets, asignaciones, derivaciones, respuestas, decisiones humanas e indicadores. Es dueño de `internal_users`, `tickets`, `ticket_requests` y `ticket_events`.
- **React (puerto 5173):** formulario de pedidos, lista y detalle de transacciones, cola y detalle de tickets, paneles. No decide fraude ni permisos.
- **PostgreSQL:** ambos servicios comparten una base en esta primera versión. Las claves foráneas mantienen integridad, pero hay acoplamiento entre los esquemas; una separación futura necesitaría eventos o proyecciones y contratos de datos entre servicios.

`screening` crea una evaluación `FRAUD`, retiene el pedido y llama a `cases` por HTTP para crear el ticket. La creación del ticket es idempotente por transacción. Si `cases` no responde, la alerta permanece guardada y retenida; la API ofrece reintentar la sincronización. No hay un worker automático en esta versión: es una limitación consciente del recorrido entre servicios.

## Estructura de archivos

```text
backend/
  schema.sql                 tablas, restricciones, índices y vista de hechos
  seed.py                    1000 pedidos históricos sintéticos
  screening/
    main.py                  rutas y modelos HTTP
    database.py              consultas y escrituras PostgreSQL
    logic.py                 señales verificables
    gateway.py               Vercel AI Gateway y modo simulado explícito
  cases/
    main.py                  rutas y modelos HTTP
    database.py              persistencia y consultas de indicadores
    workflow.py              transiciones y permisos
  tests/                     pruebas pytest
frontend/src/
  App.jsx                    navegación y datos compartidos
  pages/
    OrderPage.jsx            formulario y casos preparados
    TransactionsPage.jsx     pedidos y evaluaciones
    TicketsPage.jsx          revisión humana
    DashboardPage.jsx        indicadores
  components/
    SignalList.jsx           señales reutilizadas en varias páginas
    StatusBadge.jsx          estados reutilizados en varias páginas
  styles/                    base y estilos de cada página
  api.js, format.js
```

Los nombres de variables y funciones son `camelCase` en Python y JavaScript, según la preferencia del usuario. Los nombres SQL originales permanecen en `snake_case` porque son parte del esquema exigido.

## Datos y evaluación

El seed genera 10 empresas, 50 clientes, 40 productos y exactamente 1000 transacciones históricas. Entra por un comando de preparación, no por el endpoint de pedidos nuevos, y no llama al LLM. El historial permite comparar importes, países, dispositivos, categorías y frecuencia. `industry_categories` define categorías de referencia para cada sector. Los pedidos nuevos siempre pertenecen a una empresa y un cliente existentes.

Cada pedido nuevo pasa por el evaluador híbrido. Si no hay señales y existe historial suficiente, guarda `NO_FRAUD` con fuente `RULES`. **Una sola señal o historial insuficiente** dispara una llamada al LLM. El LLM devuelve `FRAUD` o `NO_FRAUD` con razones; el backend valida el resultado. Si la llamada falla, el pedido queda retenido para reintento. Un `FRAUD` abre un ticket; solo una persona bloquea o libera definitivamente.

La llamada real usa Vercel AI Gateway y requiere `AI_GATEWAY_API_KEY` en el entorno. El modo `DEMO_LLM_MODE=mock` existe para probar el recorrido sin gastar créditos; la interfaz lo identifica como simulado. No se presenta ese modo como una evaluación de IA real.

## Flujo y seguridad

El ticket pasa por `OPEN`, `IN_REVIEW`, `WAITING_ON_DEPARTMENT` y `RESOLVED`. `resolution` indica `CONFIRMED_FRAUD` o `FALSE_ALARM`. Cada transición comprueba estado, rol, departamento y persona asignada en el backend. Las escrituras de ticket, pedido e historial se realizan dentro de una transacción PostgreSQL. El detalle está en `development/flow.md`.

Hay datos sintéticos y actores de demostración. La elección de actor desde la interfaz permite probar roles, pero **no es autenticación real**; cualquier usuario local podría escoger otro perfil. El inicio de sesión único está fuera de alcance. Para un entorno real harían falta autenticación, sesiones, secretos propios por servicio, controles de red y observabilidad. Las consultas SQL son parametrizadas y la clave del gateway no se guarda en Git.

## Indicadores y pruebas

`live_transaction_facts` es la vista SQL común que excluye el seed de los indicadores operativos. De ella salen volumen, importes y porcentaje señalado por día, país, canal, empresa y cliente. Los desgloses de productos y categorías unen esa vista a las líneas de pedido. Los tickets aportan tiempos de resolución, distribución por departamento y falsas alarmas.

`pytest` cubre señales individuales, ausencia de clave y un recorrido completo con PostgreSQL real en un esquema temporal: seed, pedido habitual, alerta de 9.400 EUR, ticket, derivación, respuesta, bloqueo e indicadores. El frontend se compila con Vite y se recorrió manualmente en el navegador. El test de integración usa un LLM simulado para no depender de una red externa.

## Concesiones de la primera versión

- Base PostgreSQL compartida entre microservicios; se priorizaron claves y un arranque sencillo.
- Sin reintento automático de la comunicación `screening` → `cases`; existe reintento explícito y el pedido permanece retenido.
- Perfiles de demostración sin autenticación real. Los permisos del flujo se comprueban en el backend, pero la identidad no está protegida.
- El seed es sintético y no permite estimar tasas reales de falsos negativos ni calibrar los umbrales de fraude.
- La política híbrida interpreta «evaluar cada transacción» como pasar cada una por el evaluador, aunque las de cero señales no llamen al LLM. Esta interpretación y su riesgo de falsos negativos deben explicarse en la defensa.
