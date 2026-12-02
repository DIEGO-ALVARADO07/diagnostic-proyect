# 040. Menú por permisos, solo lectura, Histórico y Programas

**Fecha:** 2 de diciembre de 2026
**Fase:** Roles 2
**Rama de código:** `dev` (commit `3981df9`)

## Por qué

Tras el paso 1, el menú todavía se elegía por el **nombre del rol**, escrito a mano en `index.php`, y `data.php` solo dejaba consultar al director de currículo y al superadmin. Por eso el directivo, el decano y el director de programa solo veían Mi perfil.

Lo que pidió el usuario:

- **Directivo:** ve las mismas pantallas que el director de currículo y usa los filtros, pero solo consulta: no crea, edita, sube ni elimina nada.
- **Decano y director de programa:** no deben entrar a Mi perfil. Deben ver de una vez los resultados de sus programas o, si no hay archivos, un aviso de que se espera al director de currículo.
- **Histórico:** el superadmin ve todo y restaura. Los demás ven los Excel cargados y cuál está activo, sin cambiar nada.
- **Botones:** quien no tiene el permiso no ve el botón.

## Qué cambió

### API

| Cambio | Detalle |
|---|---|
| `GET /users/me` y `PATCH /users/me` | Devuelven `permissions`: los códigos activos del rol. El superadmin recibe todos. |
| `require_any_permission(...)` | Nueva dependencia: basta con uno de los permisos. |
| Alcance de programas | `modules/faculties/scope.py` → `program_scope(db, account)`. Decano: programas de sus facultades activas. Director de programa: los suyos. Los demás: `None` (todos). |
| `GET /excel/dashboard/compare` | Pide `view_results` **o** `view_programs` y aplica el alcance. También en los promedios y los hallazgos; "Sin programa" no entra. `scope_programs` lista los programas de la cuenta. Una prueba cargada sin esos programas llega vacía, no "a la espera". |
| `GET /excel/dashboard/imports` | Lista sin desactivadas. Antes pedía `manage_imports`; ahora `view_history`. |
| Migración `0015_scoped_programs` | Da `view_programs` a `decano` y `director_programa`. `catalog.py` queda igual. |

### Frontend

- **Menú armado con los permisos.** Cada enlace dice qué permiso pide; `menuDeLaCuenta()` quita lo demás, y también los módulos que se queden vacíos. Seguridad y Cursos eliminados siguen siendo solo del superadmin.
- **Pantalla de inicio:** la primera del menú, o sea Dashboard, o Programas para el decano y el director de programa. `redirigir('')` y el logo llevan allí.
- **El nombre del rol** de la barra lateral viene de la API (`role_name`), así que también se ven bien los roles propios.
- **`data.php`:** `DASHBOARD_PERMISSIONS` dice qué permiso pide cada consulta, en lugar de la lista de roles.
- **`api_client.php`:** `permisosDeSesion()`, `esSuperadmin()` y `tienePermiso()`.
- **`<body data-permissions>`** lleva los permisos y `shared/js/permissions.js` exporta `can()`.

**Solo lectura según el permiso:**

| Pantalla | Sin el permiso |
|---|---|
| Cursos (`manage_courses`) | No aparecen el formulario de crear, el periodo para inscribir, "Agregar estudiantes", "Eliminar" ni "Quitar". |
| CORHUILA (`manage_corhuila_programs`) | No aparece "Recalcular cruce"; la lista "Sin programa" dice "Por asignar", sin select. |
| Dashboard, ESE y CORHUILA (`upload_excel`) | No aparecen los botones para subir archivos. Los avisos dicen que se espera al director de currículo. |
| Importaciones (`manage_imports`) | Solo las vigentes, sin la columna de acciones. Restaurar sigue siendo solo del superadmin. La tabla gana la columna **Prueba** (ESE o CORHUILA y periodo). |

**Pantalla nueva: Programas** (`partials/programs/`)

- Una fila por programa. ESE muestra promedio, nivel y "presentaron de total"; CORHUILA, lo mismo.
- Filtros Año → Periodo → Momento (solo ESE) y búsqueda por nombre.
- El decano y el director de programa ven todos sus programas, también los que no tienen resultados ("Sin resultados").
- Si no hay archivos, avisa que se espera al director de currículo. Si la cuenta no tiene programas, pide hablar con el administrador.
- En el paso 3 se le agregan la trazabilidad M1 → M2 → CORHUILA → M3 y el promedio estricto.

### Menús resultantes

| Rol | Menú |
|---|---|
| Superadmin | Dashboard; **Manejo estudiantil** (Matriculados, Programas, ESE, CORHUILA, Importar Excel, Estudiantes y Cursos); **Histórico** (Importaciones y Cursos eliminados); **Seguridad** (Usuarios, Crear cuenta, Roles, Permisos y Facultades); y Mi perfil. |
| Director de currículo | Dashboard; **Manejo estudiantil** (Programas, ESE, CORHUILA, Importar Excel, Estudiantes y Cursos); **Histórico** (Importaciones, solo consulta); y Mi perfil. |
| Directivo | Dashboard; **Manejo estudiantil** (Programas, ESE, CORHUILA, Estudiantes y Cursos); **Histórico** (Importaciones); y Mi perfil. Todo de solo lectura. |
| Decano y director de programa | **Manejo estudiantil** (Programas, con solo sus programas) y Mi perfil. Al entrar se abre Programas. |

## Verificación

- **Pruebas:** 200 pasan; antes eran 197. Las nuevas cubren:
  - los permisos de `/users/me`, también con el rol desactivado;
  - el alcance por rol, incluida la facultad desactivada y el decano sin facultad;
  - `compare` con alcance;
  - los permisos de las rutas;
  - la cadena de migraciones con `0015`.
- `php -l` y `node --check` sin errores.
- **MySQL local:** respaldo `antes-0015` y migración `0015` aplicada.
- **En el navegador**, con cuentas de prueba de cada rol creadas en la base local:

  | Rol | Resultado |
  |---|---|
  | Decano (facultad con 2 programas) | Entra a Programas y ve solo sus 2 programas. Pedir otro programa devuelve vacío. `data.php` responde 403 en estudiantes, cursos, resultados, catálogo y activa, y Dashboard, ESE, Estudiantes, Importaciones y Usuarios lo devuelven a Programas con "No tienes permiso". |
  | Director de programa | Solo su programa. |
  | Decano sin facultad | Aviso "Tu cuenta aún no tiene programas asignados", sin filtros vacíos. |
  | Directivo | Menú completo de consulta. Cursos sin crear, agregar, eliminar ni quitar. CORHUILA sin subir ni recalcular. Dashboard sin subir. Importaciones con 2 filas y sin acciones. Crear un curso por `data.php` → 403. |
  | Director de currículo | Igual que antes, más Programas e Histórico de consulta. |
  | Superadmin | Todo, con Desactivar en Importaciones. Programas muestra los 18 programas y la búsqueda filtra. |

- **Limpieza:** las cuentas y la facultad de prueba se eliminaron con los servicios. `deletion_log` guarda esas 7 eliminaciones, a nombre de "Limpieza de pruebas (Claude, paso 2)", sin atribuírselas a una cuenta real. Quedan 2 cuentas y ninguna facultad.
