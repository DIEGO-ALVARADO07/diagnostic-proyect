<?php
// Usuarios (solo superadmin): cuentas activas y desactivadas. Lo llena
// js/main.js con partials/shared/admin.php.
?>
<div data-admin-users data-csrf-token="<?= h($csrfToken) ?>" data-current-user="<?= h($usuario['id'] ?? '') ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">SEGURIDAD</p>
            <h1>Usuarios</h1>
            <p>Edita, desactiva o recupera las cuentas de la plataforma. Desactivar es el primer paso: la cuenta deja de entrar, pero se conserva.</p>
        </div>
        <a class="button button-primary" href="index.php?view=create_user"><span>＋</span> Crear cuenta</a>
    </section>

    <section class="panel module-panel">
        <div class="list-summary" data-users-summary>
            <div><strong data-count="active">—</strong><span>cuentas activas</span></div>
            <div><strong data-count="inactive">—</strong><span>desactivadas</span></div>
            <div><strong data-count="scoped">—</strong><span>con facultades o programas</span></div>
        </div>

        <div class="admin-tabs" role="tablist">
            <button type="button" class="admin-tab is-active" data-tab="active" role="tab">Activas</button>
            <button type="button" class="admin-tab" data-tab="inactive" role="tab">Desactivadas <span class="admin-count" data-count-tab>0</span></button>
        </div>

        <p class="admin-status" data-status role="status" aria-live="polite"></p>

        <div class="table-toolbar">
            <label class="search-box"><span>⌕</span><input type="search" data-search placeholder="Buscar por nombre, correo o usuario"></label>
            <select class="select-control" data-role-filter aria-label="Filtrar por rol">
                <option value="">Todos los roles</option>
            </select>
        </div>

        <div data-panel="active">
            <div class="table-wrap">
                <table class="admin-table">
                    <thead><tr><th>PERSONA</th><th>USUARIO</th><th>ROL</th><th>FACULTADES O PROGRAMAS</th><th></th></tr></thead>
                    <tbody data-rows="active"><tr><td colspan="5" class="admin-loading">Cargando cuentas…</td></tr></tbody>
                </table>
            </div>
        </div>
        <div data-panel="inactive" hidden>
            <div class="table-wrap">
                <table class="admin-table">
                    <thead><tr><th>PERSONA</th><th>USUARIO</th><th>ROL</th><th>DESACTIVADA</th><th></th></tr></thead>
                    <tbody data-rows="inactive"></tbody>
                </table>
            </div>
        </div>
        <p class="table-footnote">Se muestran hasta 100 cuentas en cada pestaña. Solo el superadmin reactiva o elimina para siempre.</p>
    </section>
</div>
