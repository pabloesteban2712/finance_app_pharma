# INSUD PHARMA — control de fraude en pedidos

Aplicación de demostración para detectar fraude en pedidos B2B y gestionar la revisión humana. Una transacción se compara con el historial disponible, se evalúa mediante un agente LLM y, si el resultado es `FRAUD`, se crea un ticket para que un revisor decida si bloquear o liberar el pedido.

## Cómo probarla

Hay dos opciones:

- **Demo pública:** entrar en [insud-web.vercel.app](https://insud-web.vercel.app/).
- **Local con Docker:** ejecutar `docker compose up --build` y abrir `http://localhost:5173`.

Docker levanta PostgreSQL, las dos APIs y el frontend con datos sintéticos. La copia local usa el LLM simulado por defecto. Para detenerla: `docker compose down`.

## Cómo funciona

1. Un cliente crea un pedido desde la interfaz.
2. `screening` valida la relación empresa-cliente y calcula señales: país o dispositivo nuevo, importe inusual frente al cliente o empresa, ráfagas, categorías nuevas, desajuste sectorial, cliente reciente e historial insuficiente.
3. Toda transacción se envía al agente LLM mediante Vercel AI Gateway. El agente devuelve `FRAUD` o `NO_FRAUD`, una explicación financiera y los códigos de evidencia.
4. Un `FRAUD` retiene el pedido y crea un ticket en `cases`.
5. Un revisor puede tomar el ticket, derivarlo a Atención al Cliente o Compliance, recibir una respuesta y resolverlo como fraude confirmado o falsa alarma.
6. La resolución bloquea o libera el pedido y queda registrada en el historial del ticket.

## Arquitectura

El proyecto tiene dos microservicios FastAPI y un frontend React con Vite:

- **`screening`**: recibe pedidos, calcula contexto histórico, llama al agente LLM y guarda evaluaciones.
- **`cases`**: crea tickets, aplica el workflow humano, valida roles y calcula indicadores.
- **`frontend`**: contiene las pantallas de acceso, nuevo pedido, transacciones, tickets y dashboard.
- **PostgreSQL**: almacena datos de referencia, transacciones, evaluaciones, tickets y eventos de auditoría.

Elegimos microservicios porque separan dos responsabilidades de negocio diferentes: la decisión automática de riesgo y la gestión humana posterior. Así cada parte tiene una API clara, se puede probar de forma independiente y refleja el tipo de arquitectura que se utiliza en plataformas reales.

En la demo, `screening` se comunica con `cases` mediante HTTP interno y ambos comparten PostgreSQL. Esta decisión reduce la complejidad de despliegue y permite conservar las relaciones y claves foráneas visibles en una prueba técnica.

En producción, cada microservicio debería ser dueño de su propia base de datos. `screening` publicaría un evento `FraudDetected` en Kafka, RabbitMQ u otro broker similar; `cases` consumiría el evento y crearía el ticket en su propia base.
El broker permitiría reintentos y desacoplaría los servicios.
No lo implementamos aquí porque el contexto es una demo pequeña y añadir un broker no mejora el recorrido que se evalúa.

## Por qué Vercel

Vercel simplifica el despliegue del frontend y de las APIs, y además ofrece AI Gateway para integrar modelos LLM mediante una interfaz única. Así podemos cambiar de modelo sin modificar la lógica de `screening`.

También facilita la conexión con Neon, una base de datos PostgreSQL gestionada desde el Marketplace de Vercel. Para la demo usamos `openai/gpt-4o-mini` como modelo inicial. En producción se podría elegir otro modelo según el equilibrio necesario entre calidad, coste, latencia y volumen de transacciones.

## Diseño del código

Aplicamos **Single Responsibility**: cada función, módulo y servicio tiene una responsabilidad concreta. Las reglas de señales, el acceso a datos, el gateway LLM, el workflow de tickets y las rutas HTTP están separados. Evitamos clases de error propias cuando FastAPI puede responder directamente con `HTTPException`.

El frontend está dividido en:

- `pages/`: una carpeta por pantalla.
- `components/`: componentes reutilizables como listas de señales y estados.
- `styles/`: estilos base y estilos específicos de cada página.

El backend separa los contratos Pydantic (`models.py`), la persistencia, la lógica de señales, el gateway y las rutas de cada microservicio.

## Desarrollo guiado por agentes

Seguimos una estructura de trabajo basada en dos roles:

- **Agente implementador**: transforma el requisito en código, pruebas y documentación.
- **Agente revisor**: comprueba arquitectura, claridad, Single Responsibility, errores, seguridad y cobertura de pruebas.

Esta separación permite que una tarea no se considere terminada solo porque compila: también debe pasar una revisión técnica. La configuración de los roles vive en `.codex/`.

El proyecto utiliza **Spec Driven Development**. `.codex/spec.md` describe el objetivo, el workflow, los roles, los contratos y las decisiones que el agente debe conocer antes de modificar el código. El spec es la fuente de contexto para implementar y revisar sin inventar requisitos.

## Pruebas

Las pruebas usan `pytest` y cubren:

- Detección de señales.
- Validación de respuestas del gateway.
- Flujo de integración con PostgreSQL.

Para ejecutarlas sin Docker:

```powershell
python -m pytest -c backend/pytest.ini backend/tests -q
```

## Estructura principal

```text
backend/
  screening/       # evaluación automática
  cases/           # tickets y workflow humano
  tests/           # pruebas pytest
  schema.sql       # modelo PostgreSQL
frontend/
  src/pages/
  src/components/
  src/styles/
.codex/spec.md      # especificación única del proyecto
.codex/agents/      # roles de implementación y revisión
docker-compose.yml
```

El alcance es una demostración técnica. SSO, autenticación real, integraciones externas, endurecimiento productivo y un broker de eventos quedan como evolución posterior.

## Próximos pasos hacia producción

- **Autenticación real:** sustituir la selección de perfil de la demo por login, sesiones o tokens, permisos persistentes y auditoría de identidad.
- **Propiedad de datos:** dar a `screening` y `cases` bases de datos separadas, con migraciones versionadas y contratos explícitos entre servicios.
- **Comunicación asíncrona:** publicar `FraudDetected` desde `screening` y consumirlo en `cases` mediante Kafka, RabbitMQ, SQS o una alternativa equivalente, con reintentos e idempotencia.
- **Tests y cobertura:** ampliar los casos unitarios, de integración y de contrato; probar errores de base de datos, caídas del gateway, duplicados, concurrencia, permisos y recuperación de mensajes. Antes de producción habría que medir la cobertura y elevarla de forma deliberada, no asumir que la cobertura de la demo es suficiente.
- **LLM en producción:** evaluar modelos con datos etiquetados, calibrar señales y umbrales, registrar coste y latencia, y monitorizar falsos positivos y falsos negativos.
- **Operación:** añadir observabilidad, métricas, trazas, alertas, gestión de secretos, rate limiting, backups y despliegues separados para desarrollo, staging y producción.
- **Datos y seguridad:** validación adicional en base de datos, retención y anonimización, control de acceso real y revisión de datos personales.
