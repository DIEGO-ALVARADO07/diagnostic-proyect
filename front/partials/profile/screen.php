<section class="module-heading">
    <div>
        <p class="eyebrow">DATOS DE LA CUENTA</p>
        <h1>Mi perfil</h1>
        <p>Consulta y actualiza la información de tu cuenta.</p>
    </div>
    <div class="profile-avatar"><?= h($usuarioInicial) ?></div>
</section>

<?php
$correoPerfil = (string) ($usuario['email'] ?? '');
$partesCorreo = explode('@', $correoPerfil, 2);
$correoPerfil = count($partesCorreo) === 2 ? mb_substr($partesCorreo[0], 0, 1) . '***@' . $partesCorreo[1] : $correoPerfil;
?>
<section class="panel module-panel profile-panel">
    <div class="profile-meta">
        <span class="role-badge role-<?= h($rol) ?>"><?= h($etiquetaRol) ?></span>
        <span class="muted">Usuario: <?= h($usuario['username'] ?? '') ?></span>
    </div>
    <form method="post" class="form-grid">
        <input type="hidden" name="csrf_token" value="<?= h($csrfToken) ?>">
        <input type="hidden" name="action" value="update_profile">
        <label class="field"><span>Nombre completo</span><input name="full_name" value="<?= h($usuario['full_name'] ?? '') ?>" required maxlength="200"></label>
        <label class="field"><span>Correo electrónico</span><input name="email" type="email" value="<?= h($usuario['email'] ?? '') ?>" required maxlength="255"></label>
        <div class="form-actions"><button class="button button-primary" type="submit">Guardar cambios <span>→</span></button></div>
    </form>
</section>

<section class="panel module-panel profile-panel profile-password">
    <div>
        <p class="eyebrow">SEGURIDAD</p>
        <h2>Cambiar contraseña</h2>
        <p>Por seguridad, la contraseña no se cambia aquí directamente: te enviamos un código a tu correo registrado (<strong><?= h($correoPerfil) ?></strong>) y con él la cambias. Al terminar, vuelves a iniciar sesión.</p>
    </div>
    <form method="post">
        <input type="hidden" name="csrf_token" value="<?= h($csrfToken) ?>">
        <input type="hidden" name="action" value="request_password_code">
        <button class="button button-secondary" type="submit">Enviarme un código <span>→</span></button>
    </form>
</section>
