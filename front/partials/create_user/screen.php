<?php
// Crear cuenta (solo superadmin). El rol y su alcance (facultades del decano o
// programas del director) los arma js/main.js con los datos de la API.
?>
<section class="module-heading">
    <div>
        <p class="eyebrow">SEGURIDAD · NUEVO ACCESO</p>
        <h1>Crear cuenta</h1>
        <p>Registra una cuenta con su rol y, si es decano o director de programa, sus facultades o programas.</p>
    </div>
    <a class="button button-secondary" href="index.php?view=users">Volver a usuarios</a>
</section>

<section class="panel module-panel create-user-panel" data-create-user data-csrf-token="<?= h($csrfToken) ?>">
    <div class="form-intro">
        <span class="form-intro-icon">＋</span>
        <div><h2>Datos de la cuenta</h2><p>Solo el superadmin crea cuentas, con el respaldo y la autorización de la institución. Los superadministradores no se crean desde aquí.</p></div>
    </div>
    <p class="admin-status" data-status role="status" aria-live="polite"></p>
    <form class="form-grid" data-form novalidate>
        <label class="field"><span>Nombre completo</span><input name="full_name" required maxlength="200" placeholder="Ej. Laura Martínez"></label>
        <label class="field"><span>Nombre de usuario</span><input name="username" required minlength="3" maxlength="80" pattern="[A-Za-z0-9._\-]+" placeholder="laura.martinez"><small>Letras, números, punto, guion o guion bajo.</small></label>
        <label class="field"><span>Correo electrónico</span><input name="email" type="email" required maxlength="255" placeholder="laura@institucion.edu"></label>
        <div data-role-slot class="field"><span>Rol</span><select disabled><option>Cargando roles…</option></select></div>
        <label class="field field-wide"><span>Contraseña inicial</span><input name="password" type="password" required minlength="12" maxlength="256" autocomplete="new-password" placeholder="Mínimo 12 caracteres"><small>Entrégala por un canal privado y pide que la cambien en Mi perfil.</small></label>
        <div class="field-wide" data-scope-slot></div>
        <div class="form-actions"><button class="button button-primary" type="submit" disabled>Crear cuenta <span>→</span></button></div>
    </form>
</section>
