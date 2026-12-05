# 052. El navegador siempre toma los archivos nuevos

**Fecha:** 5 de diciembre de 2026
**Fase:** Arreglo, después de la bitácora 051
**Rama de código:** `dev` (commit `8dfba1e`)

## Por qué

El usuario entró como decano y en Por estudiante no vio el aviso nuevo de "búsqueda sin resultados" ([bitácora 051](051-quienes-no-presentaron-y-filtros.md)). Parecía que el cambio había quedado solo para algunos roles.

Se revisó:

- El código no distingue por rol: el aviso sale para quien busque y no encuentre a nadie.
- Con dos decanos de prueba, uno de Ingeniería y otro de Medicina Veterinaria (la facultad del decano que entró), el aviso salió completo. El de Medicina Veterinaria buscó por documento al mismo estudiante, y Participación lo encontró con la etiqueta "Sin pruebas en el sistema".
- La causa más probable es la **caché del navegador**. `index.php` cargaba los estilos y el JavaScript sin versión (`partials/student_trace/js/main.js`), así que el navegador podía seguir usando la copia que guardó antes del cambio. Esa copia tenía el aviso pequeño.

## Qué cambió

En `front/index.php`:

- **`conVersion($ruta)`** agrega la fecha del archivo a la ruta (`main.js?v=1796421850`). La usan `dashboard.css`, los estilos de cada pantalla, `dashboard.js` y el `js/main.js` de la pantalla. Cuando el archivo cambia, cambia la ruta y el navegador lo descarga de nuevo.
- **`mapaDeModulos()`** escribe un `<script type="importmap">` antes del módulo de la pantalla. Lleva los 50 `.js` de `partials/`, cada uno con su versión.
  - Así, los `import` entre módulos (por ejemplo `../../shared/js/api.js`) también piden la versión nueva.
  - Si cambia un archivo compartido, ninguna pantalla se queda con la copia vieja.

Nadie tiene que recargar con Ctrl + F5 después de una actualización.

## Comprobado en el navegador

Con un decano de prueba de Medicina Veterinaria, en Participación, Por estudiante y Progreso por programa:

- Todos los `.css` y `.js` se pidieron con `?v=`, sin ninguno sin versión. Eso incluye los módulos importados: `shared/js/api.js`, `dom.js` y `format.js`.
- El mapa tiene las 50 entradas.
- No hubo errores en la consola.
- El aviso de búsqueda sin resultados salió completo.

**Registros de prueba marcados:**

- Las cuentas "Prueba Decano (pruebas apoyadas en Claude)" se borraron al terminar.
- La revisión del aviso dejó las filas 113 a 121. Incluyen un intento de ingreso fallido (117), de cuando se escribió la contraseña de la cuenta anterior; se renombró a "prueba.decano (pruebas apoyadas en Claude)".
- La prueba de las versiones dejó las filas 122 a 125.
- Todas llevan la Nota "Prueba hecha con apoyo de Claude (asistente de IA) al revisar: …. No es actividad real de una persona.".
- Las filas 111 y 112 son los ingresos del decano real y no se tocaron.

## Al actualizar otro equipo

No hay migración. Basta traer el código. La primera visita después de actualizar ya descarga los archivos nuevos.
