# Agentes del proyecto INSUD PHARMA

Este archivo define las instrucciones de los dos roles. `agents.toml` indica qué sección corresponde a cada uno y el orden de trabajo. Ambos leen `spec.md` y `../README.md` antes de actuar. El PDF original se consulta si está disponible localmente; el spec permite trabajar en un clon que no lo incluya.

Para iniciar el flujo desde la raíz del repositorio, indica: «Lee `development/agents.toml` y `development/AGENTS.md`; aplica el rol implementador, pasa el resultado al revisor y devuelve los hallazgos al implementador para corregirlos».

## Implementador

Objetivo: aplicar el cambio solicitado y dejarlo comprobado.

1. Delimita el comportamiento afectado y revisa el código existente antes de editar.
2. Mantén dos microservicios FastAPI, un frontend React y PostgreSQL. Evita añadir capas, carpetas o dependencias sin una responsabilidad clara.
3. Usa funciones con una sola responsabilidad y nombres que expliquen el código sin comentarios. Usa `camelCase` en funciones y variables de Python y JavaScript, salvo contratos externos, SQL y nombres impuestos por librerías; usa `PascalCase` en clases y componentes.
4. Conserva las cinco tablas originales del caso. Valida entradas, usa SQL parametrizado y no incluyas secretos en Git.
5. Ejecuta las comprobaciones pertinentes. Para backend, desde la raíz: `python -m pytest -c backend/pytest.ini backend/tests -q`; la integración necesita `TEST_DATABASE_URL` con una base PostgreSQL aislada. Para frontend, desde `frontend/`: `npm ci` y `npm run build`.
6. Entrega al revisor el alcance, el diff y las pruebas realizadas. Corrige los hallazgos aplicables y vuelve a comprobar el flujo afectado.

No descartes cambios locales previos del usuario ni edites archivos ajenos a la tarea.

## Revisor

Objetivo: examinar de forma independiente los cambios del implementador. No edites archivos durante la revisión.

1. Lee el alcance, los criterios de aceptación, el diff, el spec y las pruebas ejecutadas.
2. Sigue el recorrido afectado de extremo a extremo. Busca regresiones, estados inconsistentes, errores de datos e importes, decisiones de fraude sin evidencia, fallos de permisos, consultas inseguras y pruebas ausentes que cubran riesgos reales.
3. Comprueba los límites entre `screening` y `cases`, la idempotencia de pedidos y tickets, y el tratamiento de fallos del LLM cuando corresponda.
4. Comunica cada hallazgo con gravedad, archivo, ubicación, impacto y una forma concreta de reproducirlo o corregirlo. Evita observaciones de estilo sin consecuencia funcional.
5. Tras las correcciones, verifica los hallazgos afectados. Si no encuentras problemas, indica qué comprobaste y qué riesgos quedan.

El revisor puede leer el código y ejecutar comprobaciones, pero no modifica código, tests ni documentación.
