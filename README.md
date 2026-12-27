# Rayos GLM cerca de Bogotá

Tarea de GitHub Actions que cada 10 minutos lee los rayos del satélite GOES-19
(instrumento GLM, archivos públicos de NOAA en AWS: bucket `noaa-goes19`, producto
`GLM-L2-LCFA`), toma los destellos de buena calidad a 150 km o menos de Bogotá y los
envía al servicio de alertas de lluvia, que los usa en modo sombra.

- `leer_rayos.py`: el lector.
- `test_leer_rayos.py`: pruebas, con un archivo real de NOAA (`glm-muestra.nc`, 27-dic-2026 20:00 UTC).
- Secreto requerido en el repositorio: `URL_RAYOS` (dirección del servicio con su clave).

Límites: GitHub puede atrasar las tareas programadas varios minutos, y en repositorios
públicos sin actividad las desactiva a los 60 días (envía un correo antes).
