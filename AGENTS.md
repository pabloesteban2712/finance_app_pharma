# Instrucciones del repositorio

## Contexto

Lee `development/spec.md` y `README.md` antes de cambiar el proyecto. El spec recoge las decisiones funcionales y visuales. Si el PDF original del caso está disponible localmente, úsalo como fuente de los requisitos; el spec permite trabajar en un clon donde el PDF no esté presente.

El proyecto tiene dos servicios FastAPI (`backend/screening` y `backend/cases`), un frontend React en `frontend/` y PostgreSQL. `main.py` selecciona la aplicación que arranca en Vercel mediante `INSUD_SERVICE`; la comunicación entre servicios se hace por HTTP.

## Forma de trabajar

- Usa el rol `implementador` para cambios de código y el rol `revisor` para examinar el resultado de forma independiente. El revisor informa de hallazgos concretos y no edita archivos; el implementador corrige los hallazgos aplicables.
- Mantén pocas capas y archivos, con una responsabilidad clara por función. Usa nombres que permitan entender el código sin comentarios explicativos.
- Usa `camelCase` en funciones y variables de Python y JavaScript, salvo nombres exigidos por SQL, librerías o contratos externos. Usa `PascalCase` para clases y componentes.
- Conserva las cinco tablas originales del caso. Valida entradas, usa SQL parametrizado y no incluyas secretos ni datos reales en el repositorio.
- No cambies archivos ajenos a la tarea ni descartes modificaciones locales previas del usuario.

## Comprobaciones

- Desde la raíz: `python -m pytest -c backend/pytest.ini backend/tests -q`. La prueba de integración necesita `TEST_DATABASE_URL` con una base PostgreSQL aislada.
- Desde `frontend/`: `npm ci` y `npm run build` cuando cambie el frontend.
- Para cambios solo de documentación o configuración de agentes, comprueba los enlaces y ejecuta `git diff --check`.
- Antes de entregar, revisa el diff e informa de qué comprobaciones se ejecutaron y de los riesgos que queden.
