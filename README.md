# INSUD PHARMA — control de fraude en pedidos

Primera versión funcional del caso técnico. Un pedido nuevo se compara con 1000 transacciones históricas sintéticas y siempre se envía al agente LLM mediante Vercel AI Gateway. Las señales sirven para construir el contexto de la evaluación, no sustituyen al LLM. Un resultado `FRAUD` abre un ticket; la decisión final de bloquear o liberar siempre la toma una persona.

## Cómo probar la aplicación

Hay dos opciones equivalentes:

1. **Entrar al despliegue público de Vercel**, sin instalar nada: [insud-web.vercel.app](https://insud-web.vercel.app/).
2. **Levantar una copia local con Docker Compose**, ejecutando `docker compose up --build` y abriendo `http://localhost:5173`.

El despliegue de Vercel es la opción más rápida para revisar la demo. Docker Compose sirve para ejecutar frontend, APIs y PostgreSQL en local, con datos sintéticos propios y sin depender del despliegue público. Las dos opciones ofrecen el mismo recorrido funcional; la copia Docker utiliza el LLM simulado por defecto.

## Despliegue en Vercel

La demostración está publicada en [insud-web.vercel.app](https://insud-web.vercel.app/). Las APIs están en [insud-screening.vercel.app](https://insud-screening.vercel.app/health) y [insud-cases.vercel.app](https://insud-cases.vercel.app/health). Los tres proyectos de Vercel apuntan a este repositorio. Cada backend es una función FastAPI independiente; ambos usan la misma base PostgreSQL de Neon. La clave de AI Gateway se configura como variable sensible de servidor en `insud-screening`.

1. Crear una base PostgreSQL gestionada, por ejemplo con la integración de Neon del Marketplace de Vercel. Obtener su URL de conexión y guardarla como `DATABASE_URL` en ambos proyectos backend. Usar una base vacía para la primera carga. Desde una terminal local con acceso a esa base, ejecutar `psql "$env:DATABASE_URL" -v ON_ERROR_STOP=1 -f backend/schema.sql` en PowerShell y después `python backend/seed.py` con la misma variable `DATABASE_URL`. El seed es repetible y comprueba que haya exactamente 1000 pedidos históricos.
2. Importar el repositorio en Vercel como proyecto `insud-cases`. Dejar la **Root Directory** en la raíz del repositorio. `pyproject.toml` declara la entrada `main:app` y las dependencias Python. Añadir `INSUD_SERVICE=cases`, `DATABASE_URL` y un `INTERNAL_SERVICE_TOKEN` largo y aleatorio. Desplegar y comprobar `https://URL-CASES/health`.
3. Importar el mismo repositorio como proyecto `insud-screening`, también con Root Directory en la raíz. Añadir `INSUD_SERVICE=screening`, el mismo `DATABASE_URL` e `INTERNAL_SERVICE_TOKEN`, `CASES_URL=https://URL-CASES`, `AI_GATEWAY_API_KEY` y `DEMO_LLM_MODE=live`. `AI_GATEWAY_MODEL` es opcional; por defecto se usa `openai/gpt-4o-mini`. Desplegar y comprobar `https://URL-SCREENING/health`.
4. Importar el repositorio una tercera vez como proyecto `insud-web`, con **Root Directory `frontend`** y framework Vite. Añadir `VITE_SCREENING_API=https://URL-SCREENING` y `VITE_CASES_API=https://URL-CASES` antes de desplegar; Vite incorpora estas URL durante la compilación.
5. En los dos proyectos backend, añadir `FRONTEND_ORIGIN=https://URL-FRONTEND` y volver a desplegarlos. Puede contener varias URL separadas por comas, sin espacios, si se usan alias. Abrir la app y probar un pedido normal y otro con una señal de riesgo.

La URL de PostgreSQL, el token interno y la clave del gateway son **secretos de servidor**: nunca deben empezar por `VITE_`. Si se cambian variables en Vercel, hay que desplegar de nuevo. Los despliegues de vista previa necesitan sus propias URL permitidas en `FRONTEND_ORIGIN` o una configuración de proxy. Las tres aplicaciones comparten datos entre entornos si usan la misma `DATABASE_URL`; para separar pruebas y producción se necesitan bases distintas.

Vercel documenta [FastAPI como función Python](https://vercel.com/docs/frameworks/backend/fastapi), [proyectos importados desde Git](https://vercel.com/docs/git) y [PostgreSQL mediante el Marketplace](https://vercel.com/docs/postgres).

## Arranque local

Se necesitan Python, PostgreSQL y Node.js. Crear un entorno Python e instalar `backend/requirements.txt`. Definir `DATABASE_URL` apuntando a una base vacía, aplicar `backend/schema.sql` con `psql -d "$env:DATABASE_URL" -v ON_ERROR_STOP=1 -f backend/schema.sql` en PowerShell y ejecutar `python backend/seed.py`. El seed se puede repetir sin duplicar los 1000 pedidos históricos.

Desde la raíz del repositorio, iniciar en dos terminales:

```text
python -m uvicorn backend.cases.main:app --host 127.0.0.1 --port 8001
python -m uvicorn backend.screening.main:app --host 127.0.0.1 --port 8000
```

Definir también `CASES_URL=http://127.0.0.1:8001`, `AI_GATEWAY_API_KEY` y el mismo `INTERNAL_SERVICE_TOKEN` en ambos procesos. `.env.example` sirve como referencia; los procesos Python no cargan `.env` automáticamente, así que hay que definir las variables en las terminales donde se ejecutan. Para una prueba local sin clave, definir `DEMO_LLM_MODE=mock` **solo** en `screening`; la interfaz indica que la evaluación es simulada. En `frontend/`, ejecutar `npm ci` y `npm run dev`, y abrir `http://localhost:5173`. Los contratos OpenAPI están en [screening](http://localhost:8000/docs) y [cases](http://localhost:8001/docs).

### Arranque local con Docker

Como alternativa a instalar Python, PostgreSQL y Node.js, Docker Compose prepara todos los servicios:

```powershell
docker compose up --build
```

La primera ejecución crea PostgreSQL, aplica `backend/schema.sql`, carga el seed histórico y arranca `cases`, `screening` y el frontend. La demo usa `DEMO_LLM_MODE=mock`, por lo que no necesita una clave del gateway. Abrir `http://localhost:5173`; las APIs quedan disponibles en `http://localhost:8000/docs` y `http://localhost:8001/docs`.

Para detener los contenedores:

```powershell
docker compose down
```

Los datos de PostgreSQL se conservan en el volumen `insud-postgres-data`. Para empezar con una base vacía, borrar ese volumen explícitamente:

```powershell
docker compose down -v
```

Este Compose es una ayuda para probar el proyecto en local. El despliegue publicado en Vercel sigue funcionando de forma independiente y no necesita Docker.

## Demostración de extremo a extremo

En la pantalla de acceso, entrar como Cliente para simular una compra. El Administrador también puede acceder a «Nuevo pedido». Con los valores iniciales, el cliente de Madrid compra 300 EUR con país, dispositivo y producto habituales. No hay señales; el agente LLM devuelve `NO_FRAUD` y no se abre ticket.

Después, cambiar «País del pedido» de `ES` a `GB` y enviar otro pedido. Esa señal envía el pedido al LLM. Con `DEMO_LLM_MODE=mock` se obtiene `FRAUD` de forma reproducible. El pedido queda retenido y aparece un ticket. Cada ticket muestra el número de la transacción vinculada y permite abrir su detalle. Cerrar sesión y entrar como Revisor: tomar el ticket, preguntar a Atención al Cliente, tomar la consulta, registrar que el cliente no reconoce el pedido y devolverla. El mismo revisor confirma el fraude. «Indicadores» mostrará el importe bloqueado y el ticket resuelto. Con un LLM real, el resultado dependerá de su respuesta; las señales y la explicación quedan visibles para revisarlo.

También se pueden probar manualmente un dispositivo nuevo, otra categoría o un cliente reciente. Empresa y cliente se eligen del seed y el backend verifica su relación. El importe se calcula desde los artículos, no desde un campo libre.

## Arquitectura

Se usan **dos microservicios FastAPI** y un frontend React con Vite:

- `screening` recibe pedidos, calcula señales, llama al agente mediante el gateway para cada transacción y guarda evaluaciones.
- `cases` crea y mueve tickets, comprueba los permisos de cada transición y calcula indicadores.
- PostgreSQL contiene las cinco tablas originales ampliadas, evaluaciones, usuarios internos, tickets, consultas, eventos y la vista `live_transaction_facts`.

El `main.py` de la raíz es la entrada común de Vercel: `INSUD_SERVICE` selecciona la aplicación FastAPI que arranca en cada proyecto. La comunicación entre microservicios la inicia `backend/screening/main.py` mediante HTTP.

En `frontend/src`, `pages/` contiene la pantalla de acceso y las cuatro pantallas funcionales, `styles/` separa la base visual y los estilos de cada pantalla, y `components/` reúne las piezas reutilizadas. En cada backend, `models.py` contiene los contratos Pydantic; `main.py` define las rutas.

`screening` llama a `cases` por HTTP para crear un ticket después de un `FRAUD`. La petición interna lleva un token compartido. Si el servicio de casos falla, la evaluación y la retención del pedido permanecen guardadas; `POST /transactions/{id}/sync-ticket` permite reintentar sin duplicar el ticket.

### Propiedad de datos y evolución a eventos

Ahora mismo ambos microservicios comparten PostgreSQL para simplificar la prueba técnica y mantener las claves foráneas visibles. Esto significa que `screening` y `cases` pueden consultar la misma base, aunque cada uno tenga responsabilidades distintas:

- `screening` es responsable de transacciones, señales y evaluaciones.
- `cases` es responsable de tickets, consultas, estados y eventos de auditoría.

En una arquitectura productiva de mayor tamaño separaríamos la propiedad física de los datos. `screening` tendría su propia base y, al detectar fraude, publicaría un evento `FraudDetected` con el identificador de la transacción y de la evaluación. `cases` consumiría ese evento y crearía el ticket en su propia base. Un broker conservaría el mensaje si `cases` estuviera temporalmente caído y permitiría reintentos sin perder el aviso. No se implementa en esta demo porque añadir Kafka, RabbitMQ o un servicio equivalente complicaría el despliegue sin mejorar el recorrido que se evalúa.

Más detalle en [el spec](development/spec.md).

El historial sintético se carga por un comando separado. No se trata como pedidos que llegan en vivo y no provoca 1000 llamadas al LLM. Para comparar patrones se usan pedidos históricos anteriores al nuevo; la señal de ráfaga cuenta también intentos recientes en vivo. El seed está marcado como `HISTORICAL` y se excluye de los indicadores operativos.

## Por qué estas dependencias

- **FastAPI y React:** exigidos por el caso. Vite permite un frontend pequeño y rápido de arrancar.
- **PostgreSQL:** exigido por el caso; sus claves, restricciones, índices y transacciones protegen el flujo de tickets.
- **psycopg con SQL explícito:** el enunciado aporta SQL y da prioridad al modelo de datos. Para este tamaño, las consultas visibles resultan más fáciles de defender que añadir un ORM y sus convenciones. Las consultas reciben parámetros, nunca valores concatenados.
- **httpx:** una dependencia ligera para la llamada HTTP entre servicios y a Vercel AI Gateway; no se necesita un framework de agentes para un cribado de un paso.
- **pytest:** pruebas de señales, errores de gateway y recorrido completo con PostgreSQL. La configuración admite nombres de pruebas en `camelCase`, como el resto de funciones y variables del proyecto.

El gateway admite el endpoint compatible con Chat Completions en `https://ai-gateway.vercel.sh/v1` y claves `AI_GATEWAY_API_KEY`; el modelo inicial configurable es `openai/gpt-4o-mini`. Véanse la [guía Python de Vercel](https://vercel.com/docs/ai-gateway/sdks-and-apis/python) y la [ficha del modelo](https://vercel.com/ai-gateway/models/openai/gpt-4o-mini).

## Datos, decisiones y seguridad

El esquema mantiene sin renombrar ni quitar columnas de `companies`, `clients`, `products`, `transactions` y `transaction_items`. Añade `industry_categories`, `fraud_evaluations`, `internal_users`, `tickets`, `ticket_requests` y `ticket_events`. Las evaluaciones y los tickets son únicos por transacción. Las líneas de pedido tienen claves foráneas y unicidad de producto; el backend calcula el total desde cantidad y precio. La evaluación guarda la versión de reglas o prompt y los códigos de señales citados. La vista `live_transaction_facts` centraliza los pedidos que cuentan en los paneles.

La política de llamada es deliberadamente conservadora: **toda transacción** se envía al LLM. Antes de la llamada se calculan país y dispositivo nuevos, importe superior a tres veces la mediana del cliente o de la empresa, dos pedidos recientes en diez minutos, categorías nuevas o fuera del perfil del sector, cliente reciente con importe alto y transferencia, e historial insuficiente. Los umbrales son de demostración, no están calibrados con fraude real. El LLM recibe esas señales junto con el contexto histórico y decide `FRAUD` o `NO_FRAUD`; una señal no es por sí sola un veredicto.

Si falta la clave, falla el proveedor o la respuesta no es válida, el pedido queda retenido para reintento; nunca se convierte en `NO_FRAUD` por defecto. El LLM no bloquea ni libera definitivamente. `cases` comprueba rol, departamento, estado y persona asignada antes de cada acción. Los cambios de ticket, pedido e historial se guardan en una transacción PostgreSQL.

La pantalla de acceso ofrece cuatro perfiles: Cliente, Lector, Revisor y Administrador. Cliente solo ve «Nuevo pedido». Lector consulta transacciones, tickets e indicadores sin modificarlos. Revisor trabaja tickets de cualquier departamento y puede cerrar los que haya tomado en la cola de Fraude. Administrador ve todas las secciones y puede además reintentar evaluaciones y sincronizar tickets pendientes. Para cambiar de perfil hay que cerrar sesión y volver a entrar; la selección se conserva al recargar la pestaña. El backend admite crear pedidos con el identificador de demostración de Cliente (`X-Actor-Id: 0`) o el de Administrador; los perfiles internos Lector y Revisor no pueden hacerlo. Los dos backend comprueban los permisos de las operaciones internas de escritura. Este acceso **es solo una simulación**: no autentica a una persona y alguien podría elegir otro perfil o enviar su identificador directamente. No debe desplegarse como control de acceso real. Se usan datos personales ficticios y la clave del gateway queda fuera de Git. El SSO, el entrenamiento de modelos, correo/chat y el endurecimiento de producción están fuera del alcance indicado.

## Indicadores

Los paneles operativos cuentan solo transacciones `LIVE`:

- **Porcentaje señalado:** evaluaciones `FRAUD` / transacciones nuevas evaluadas. Los casos con evaluación pendiente deben mostrarse aparte si se usa la métrica para operación diaria.
- **Importe retenido:** suma de pedidos `HELD_FOR_REVIEW`; **importe bloqueado:** suma de pedidos `BLOCKED`, siempre en EUR en la demo.
- **Porcentaje de falsas alarmas:** tickets cerrados como `FALSE_ALARM` / tickets resueltos.
- **Tiempo de resolución:** promedio de `resolved_at - created_at` en tickets resueltos.
- **Desgloses:** volumen e importe por día, país, canal, empresa, cliente, categoría y producto. Un pedido con varios productos cuenta una vez en cada producto que contiene; el importe de producto usa sus líneas, no todo el pedido.

KPI de **calidad de datos** a vigilar: porcentaje de pedidos con líneas, coincidencia entre total y suma de líneas, clientes con empresa válida, dispositivos informados, pedidos duplicados rechazados y evaluaciones pendientes de reintento. KPI de **adopción**: porcentaje de tickets tomados, tiempo hasta la primera acción, porcentaje resuelto dentro del día, consultas respondidas y uso de los paneles por departamento. Estos KPI están definidos para el seguimiento futuro; no todos tienen gráfico en la primera versión.

## Pruebas y estado

Desde la raíz del repositorio, ejecutar `python -m pytest -c backend/pytest.ini backend/tests -q`. Las pruebas unitarias no requieren base ni clave. Para incluir la prueba de integración, definir `TEST_DATABASE_URL` apuntando a una base PostgreSQL **de pruebas** en la que se pueda crear un esquema temporal. La prueba crea un esquema con nombre único y lo elimina al terminar; no modifica tablas de otros esquemas. Con una base local PostgreSQL real se han ejecutado **9 pruebas correctas**. Desde `frontend/`, `npm run build` compila la interfaz. También se recorrió el caso completo en la interfaz local con el modo LLM simulado.

Limitaciones más importantes para una siguiente iteración: autenticación real; reintento automático de sincronización de tickets; verificación de importes también en la base de datos; migraciones versionadas; evaluación con clave real del gateway; pruebas de carga y de fallos entre servicios; calibración de señales con datos etiquetados. El PDF recibido menciona datos de ejemplo, pero no traía ficheros de seed adjuntos; por eso se generaron los 1000 pedidos sintéticos.
