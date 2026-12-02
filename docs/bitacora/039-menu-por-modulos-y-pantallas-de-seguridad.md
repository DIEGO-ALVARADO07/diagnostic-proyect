# 039. Menú por módulos y pantallas de Seguridad

**Fecha:** 2 de diciembre de 2026
**Fase:** Roles 1b (frontend)
**Rama de código:** `dev` (commit `7ba6a08`)

## Por qué

El paso 1a dejó en la API los roles, los permisos, las facultades y la eliminación en dos pasos, pero sin pantallas: el superadmin solo podía crear directivos y directores de currículo, y no tenía cómo crear facultades ni vincular decanos.

Además, con las pantallas nuevas el menú del superadmin pasaba de 12 opciones. El usuario pidió agruparlo **por módulos** que se despliegan: uno de **Seguridad**, otro de **Manejo estudiantil** y otro de **Histórico**.

## Qué cambió

Solo el frontend. **No hay cambios en la API ni migraciones.**

### Menú por módulos

| Rol | Menú |
|---|---|
| Superadmin | Dashboard; **Manejo estudiantil** (Matriculados, ESE, CORHUILA, Importar Excel, Estudiantes y Cursos); **Histórico** (Importaciones y Cursos eliminados); **Seguridad** (Usuarios, Crear cuenta, Roles, Permisos y Facultades); y Mi perfil. |
| Director de currículo | Dashboard; **Manejo estudiantil** (ESE, CORHUILA, Importar Excel, Estudiantes y Cursos); y Mi perfil. |

- Cada módulo es un `<details>`: se abre y se cierra sin JavaScript. El que contiene la pantalla abierta arranca desplegado y resaltado.
- En `index.php`, un elemento con `group` es un módulo y uno con `view` es un enlace. `vistasDelMenu()` aplana el menú para validar la vista pedida, como antes.
- En el celular, abrir o cerrar un módulo ya no cierra el menú; solo lo cierra elegir una pantalla.
- Directivo, decano y director de programa siguen viendo solo Mi perfil hasta el paso 2.

### Pantallas de Seguridad (solo superadmin)

| Pantalla | Qué hace |
|---|---|
| **Usuarios** | Pestañas Activas y Desactivadas, búsqueda y filtro por rol. **Editar** (nombre, correo, usuario, rol, alcance y contraseña nueva opcional), **Desactivar**, **Reactivar** y **Eliminar para siempre**. |
| **Crear cuenta** | Todos los roles activos que inician sesión, menos superadmin. Decano → casillas de facultades; director de programa → casillas de programas con buscador. Avisa antes de enviar si falta el alcance. |
| **Roles** | Crear o editar: nombre, descripción, "Puede iniciar sesión" y permisos agrupados. Etiqueta **Sistema**. Al superadmin solo se le cambia el nombre. |
| **Permisos** | Crear y renombrar, y ver qué roles tienen cada uno. Los del sistema no se desactivan. |
| **Facultades** | Crear o editar con la lista de programas. Un programa de otra facultad aparece **bloqueado** con el nombre de esa facultad. Arriba, cuántos programas tienen o no facultad. |

En todas, la pestaña de desactivados ofrece **Reactivar** y **Eliminar para siempre**. Si la API no lo permitiría, el botón aparece bloqueado y al pasar el mouse explica por qué:

- un rol del sistema o con cuentas;
- un permiso que algún rol tiene;
- una facultad con decanos.

Al reactivar, la pantalla vuelve a la pestaña de activos.

### Confirmaciones

| Acción | Ventana |
|---|---|
| Desactivar | Roja, con los datos del registro. |
| Reactivar | Verde. |
| **Eliminar para siempre** | Roja; avisa que no se puede deshacer y pide **escribir el nombre exacto**: el usuario de la cuenta, el código del rol o del permiso, o el nombre de la facultad. |

Los formularios de editar y crear se abren en una ventana que muestra el error de la API sin cerrarse, así no se pierde lo escrito.

### Cómo está armado

| Archivo | Qué es |
|---|---|
| `partials/shared/admin.php` | Proxy nuevo, **solo superadmin**. Consultas con una lista fija de rutas; cambios con `{entity, action, id, data}`, token CSRF y solo los campos que la API acepta en cada entidad. Convierte el `204` de la API en `{"ok": true}`. |
| `partials/shared/js/admin.js` | Llamadas al proxy, ventana con formulario, confirmación con nombre escrito, pestañas, lista de casillas con buscador (sin importar tildes) y etiquetas. |
| `partials/shared/js/account-scope.js` | Rol y alcance de una cuenta, compartido por Crear cuenta y Editar. |
| `partials/shared/js/permission-groups.js` | Grupos y orden de los permisos. |
| `partials/shared/admin.css` | Estilos de las cinco pantallas; absorbe `users/style.css`, que se borró. |
| `partials/{users,create_user,roles,permissions,faculties}/` | `screen.php` y `js/main.js` de cada pantalla. |

- `index.php` ya no procesa `create_user` ni `deactivate_user`, ni carga la lista de usuarios: lo hacen las pantallas en JS.
- `dashboard.js` pierde el filtro de la tabla vieja de usuarios.
- El `pattern` del nombre de usuario lleva el guion escapado (`[A-Za-z0-9._\-]+`). Los navegadores actuales evalúan `pattern` con la bandera `v`, y sin escapar la expresión era inválida y no se aplicaba.
- `.claude/launch.json` (local, sin versionar) arranca la API y el front del repositorio para probar.

## Verificación

- `php -l`, `node --check` y una revisión de que cada `import` apunta a una función exportada: sin errores.
- El backend no cambió; sus pruebas siguen en 197.
- **En el navegador**, con la base local y la sesión del superadmin, a 1280 px y a 375 px (móvil):

  | Prueba | Resultado |
  |---|---|
  | Menú | Tres módulos; el de la pantalla abierta, desplegado. En el móvil, abrir un módulo no cierra el menú. |
  | Facultades | Se creó "Facultad de Prueba Claude" con Ingeniería de Sistemas. Al crear otra, Sistemas aparece bloqueado "En Facultad de Prueba Claude". El buscador filtra. |
  | Crear cuenta | Decano sin facultad: avisa "Un decano necesita al menos una facultad." Con la facultad: se creó. |
  | Usuarios | Editar: pasó de decano a director de programa con Ingeniería Ambiental, y la tabla lo mostró. Desactivar y Eliminar para siempre: con texto equivocado no elimina; con el usuario exacto, sí. |
  | Roles | Se creó "Auditor de Prueba Claude" (código `auditor_de_prueba_claude`) con 2 permisos; luego se desactivó y se eliminó para siempre. |
  | Permisos | Se creó, desactivó y eliminó un permiso propio; la tabla muestra qué roles tienen cada permiso. |
  | Facultad | Desactivar, Reactivar, Desactivar y Eliminar para siempre. |

- Los datos de prueba se eliminaron. En la base quedaron 6 roles, 18 permisos, 2 cuentas y ninguna facultad. `deletion_log` guarda las 4 eliminaciones de la prueba (cuenta, permiso, rol y facultad), como corresponde.
- No se probó con una cuenta de director de currículo. Su menú usa el mismo código que el del superadmin.
