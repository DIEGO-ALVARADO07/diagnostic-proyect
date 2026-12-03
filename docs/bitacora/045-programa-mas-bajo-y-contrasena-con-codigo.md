# 045. Programa más bajo por prueba, y contraseña con código al correo

**Fecha:** 3 de diciembre de 2026
**Fase:** Arreglos tras la revisión del usuario
**Rama de código:** `dev` (commits `e013394`, `fdb6610`, `8215a77`, `3958a49` y `1294c42`)

## Por qué

1. **Dashboard.** En "Programa más bajo" aparecía Ingeniería Agronómica como si no tuviera registros, porque no presentó CORHUILA, y no se veía cuál era el más bajo de CORHUILA. El usuario pidió ver en ese mismo recuadro el más bajo de ESE y el de CORHUILA. La "competencia más baja en común" se deja como estaba.
2. **Contraseña.** Nadie debe cambiar su contraseña directamente desde su menú. El usuario lo definió así:
   - Hay que pedir un **código** que llega al correo registrado, y al ingresarlo se puede poner la nueva. Funciona desde Mi perfil y desde el login ("¿Olvidaste tu contraseña?").
   - En Usuarios → Editar, al principio se dejó el campo para que el superadmin escribiera la contraseña de otra cuenta. El usuario lo corrigió (ver "El superadmin, con el código de la persona"): debe haber un botón que envíe el código a esa persona y, solo con el código que ella le dicte, poner la nueva.
   - La contraseña inicial al crear la cuenta **se mantiene**.
   - Por ahora lo funcional; después se pule. En desarrollo, el correo va a Mailpit.

## Qué cambió

### Dashboard

- `GET /excel/dashboard/compare` devuelve también `worst_program_ese` y `worst_program_corhuila`: el programa con el menor nivel promedio dentro de cada prueba, con su nivel y su promedio. "Sin programa" no compite.
- `worst_program`, que une las dos pruebas, se conserva.
- El recuadro "Programa más bajo" tiene dos columnas, ESE y CORHUILA; en el celular quedan una debajo de la otra. Si una prueba no tiene archivo en el periodo, lo dice.
- Después, a pedido del usuario (`8215a77`), el recuadro **"Competencia más baja en común"** tomó la misma forma para que los dos se vean iguales:
  - Una columna para ESE y otra para CORHUILA, cada una con la competencia, su promedio en esa prueba y "Promedio de las dos".
  - En los dos recuadros, el título, los textos y la línea que divide las columnas quedan **centrados**.
  - Los dos miden lo mismo: 187 px en una ventana de 1400 px.

Ejemplo, 2026-2:

| Prueba | Programa más bajo | Nivel promedio | Promedio |
|---|---|---|---|
| ESE | Ingeniería Agronómica | N1,08 | 89,33 |
| CORHUILA | Ingeniería Industrial–Pitalito | N2,09 | 139,09 |

### Contraseña con código

**API**

| Pieza | Qué hace |
|---|---|
| `password_code_service.py` | Pedir, confirmar y usar el código (reglas abajo). |
| `POST /auth/password/code` | Envía el código. Si el correo no está registrado, avisa (ver abajo). |
| `POST /auth/password/verify` | Confirma el código sin gastarlo. |
| `POST /auth/password/reset` | Cambia la contraseña, gasta el código y cierra todas las sesiones. |
| Tabla `password_codes` (migración `0017`) | Solo el hash del código. |
| `core/mailer.py` | Envía por SMTP con `SMTP_*` de `core/.env`. Sin `SMTP_HOST`, guarda el `.eml` en `outbox/` (ignorado en git). |
| `PATCH /users/me` | Ya no acepta `password` (`ProfileUpdateRequest` con `extra="forbid"`). |
| `PATCH /users/{id}` | Ya no acepta `password` (ver abajo). |
| `scripts/reset_db.py` | Vacía `password_codes` junto con las cuentas. |

Reglas del código:

- Son 6 dígitos, vencen en **15 minutos** y se gastan al usarlos.
- Admiten **5 intentos** fallidos.
- Uno nuevo anula los anteriores, y no se envía otro antes de **60 segundos**.

**Frontend**

| Pieza | Qué cambió |
|---|---|
| **Mi perfil** | Sin campo de contraseña. Recuadro "Cambiar contraseña" con el correo enmascarado (`p***@…`) y el botón **Enviarme un código**; la acción `request_password_code` envía el código y sigue en `recuperar.php`. |
| **`recuperar.php`** (página nueva, sin sesión) | Correo → código → contraseña nueva y confirmación. El estado va en la sesión del servidor. Al terminar se limpia la sesión y vuelve al login con "Tu contraseña se cambió". Tiene "Enviar otro código" y "Usar otro correo". |
| **Login** | Enlace "¿Olvidaste tu contraseña?" y el aviso de contraseña cambiada. |
| **Usuarios → Editar** | En la cuenta propia no hay contraseña, solo una nota. En otra cuenta, ver abajo. |

### El superadmin, con el código de la persona (`3958a49`)

El campo libre de contraseña en **Usuarios → Editar** se reemplazó por la sección **Contraseña**:

1. **Cambiar contraseña** envía el código al correo de esa persona y muestra el correo enmascarado.
2. La persona se lo dicta. Se escribe y se pulsa **Verificar código**.
3. Con el código correcto aparecen la contraseña nueva y su confirmación; **Guardar contraseña** la cambia y cierra las sesiones de esa cuenta.

- El botón pasa a **Enviar otro código**.
- Enter en esos campos no envía el formulario de la ventana.

Del lado de la API:

| Pieza | Qué hace |
|---|---|
| `POST /users/{id}/password/code`, `/verify` y `/reset` | Solo superadmin. Usan las mismas reglas del código; no sirven para su propia cuenta. |
| `PATCH /users/{id}` | Ya no acepta `password`: nadie escribe la contraseña de otro. |
| `admin.php` | Deja pasar `password_code`, `password_verify` y `password_reset`, solo para cuentas. |
| Correo | Advierte que el código solo se le dicta al administrador. |

### Correo no registrado (`1294c42`)

Al principio, pedir un código con un correo no registrado respondía lo mismo que con uno registrado ("Si el correo está registrado, te enviamos un código"). Así nadie podía averiguar qué correos existen. El usuario lo vio como un error: la página pasaba al paso del código aunque no se hubiera enviado nada.

- `POST /auth/password/code` responde **`404`**: "No hay una cuenta activa con ese correo. Revisa que esté bien escrito o pídele ayuda al administrador." No se envía nada.
- Cuando sí se envía, el mensaje dice a qué correo, enmascarado. Si ya se envió uno hace menos de un minuto, lo dice.
- `recuperar.php` se queda en el primer paso, con el error y el correo escrito, para corregirlo.
- **A tener en cuenta:** con esto, quien use esa página puede saber si un correo está registrado. Se aceptó por ser una aplicación interna. Si más adelante se publica, conviene volver al mensaje igual para todos o limitar los intentos por IP.

**Configuración local:** `core/.env` recibió `SMTP_HOST=127.0.0.1` y `SMTP_PORT=1025`, el Mailpit que trae Laragon; ahí no van contraseñas. `core/.env.example` documenta las variables.

## Verificación

- **Pruebas:** 227 pasan (eran 218). Las nuevas cubren:
  - el correo desconocido o la cuenta inactiva: `404` y ningún correo enviado;
  - que solo se guarde el hash;
  - la espera de un minuto y que el código nuevo anule el anterior;
  - el cambio con cierre de sesiones y el código gastado;
  - los intentos agotados y el vencimiento;
  - que el perfil no acepte contraseña;
  - que editar una cuenta no acepte contraseña;
  - que el superadmin cambie la de otra cuenta solo con su código, y no la suya;
  - que esas rutas sean solo del superadmin;
  - que las rutas sean públicas;
  - los programas más bajos por prueba;
  - la migración `0017` en la cadena.
- **MySQL local:** respaldo `antes-0017` y migración `0017` aplicada.
- **Navegador y Mailpit**, con cuentas de prueba:
  - **Mi perfil** sin campo de contraseña. "Enviarme un código" llega a Mailpit.
  - Un código errado lo rechaza; el correcto lleva a la contraseña nueva; si no coinciden, lo avisa.
  - Al guardar vuelve al login con el aviso: la contraseña vieja ya no entra y la nueva sí.
  - **Login:** "¿Olvidaste tu contraseña?" envía el código. Un correo no registrado dice "No hay una cuenta activa con ese correo", se queda en el primer paso con el correo escrito y no envía nada. Pedirlo de nuevo antes de un minuto dice que ya se envió.
  - **Usuarios → Editar:** en la cuenta propia no hay contraseña. En otra, **Cambiar contraseña** envió el código a Mailpit; un código errado se rechazó y el correcto habilitó la nueva. Al guardar, la vieja dejó de entrar y la nueva sí. El botón quedó en "Enviar otro código".
  - **Dashboard:** el recuadro muestra los dos programas más bajos.
- **Limpieza:** se eliminaron las cuentas de prueba y sus códigos, y los 2 correos de Mailpit. `deletion_log` suma 2 registros, a nombre de "Limpieza de pruebas (Claude, código de contraseña)". Tu facultad y tus cuentas no se tocaron.
