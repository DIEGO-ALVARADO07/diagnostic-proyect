<?php
// Roles (solo superadmin): qué permisos tiene cada rol. Lo llena js/main.js.
?>
<div data-admin-roles data-csrf-token="<?= h($csrfToken) ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">SEGURIDAD</p>
            <h1>Roles</h1>
            <p>Cada rol tiene un conjunto de permisos. El superadmin los tiene todos siempre. Desactivar un rol corta el acceso de sus cuentas.</p>
        </div>
        <button type="button" class="button button-primary" data-create><span>＋</span> Crear rol</button>
    </section>

    <section class="panel module-panel">
        <div class="admin-tabs" role="tablist">
            <button type="button" class="admin-tab is-active" data-tab="active" role="tab">Activos</button>
            <button type="button" class="admin-tab" data-tab="inactive" role="tab">Desactivados <span class="admin-count" data-count-tab>0</span></button>
        </div>
        <p class="admin-status" data-status role="status" aria-live="polite"></p>

        <div data-panel="active">
            <div class="table-wrap">
                <table class="admin-table">
                    <thead><tr><th>ROL</th><th>CÓDIGO</th><th>INICIA SESIÓN</th><th>PERMISOS</th><th>CUENTAS</th><th></th></tr></thead>
                    <tbody data-rows="active"><tr><td colspan="6" class="admin-loading">Cargando roles…</td></tr></tbody>
                </table>
            </div>
        </div>
        <div data-panel="inactive" hidden>
            <div class="table-wrap">
                <table class="admin-table">
                    <thead><tr><th>ROL</th><th>CÓDIGO</th><th>CUENTAS</th><th>DESACTIVADO</th><th></th></tr></thead>
                    <tbody data-rows="inactive"></tbody>
                </table>
            </div>
        </div>
        <p class="table-footnote">Los roles marcados "Sistema" no se eliminan para siempre. Un rol solo se elimina si está desactivado y sin cuentas.</p>
    </section>
</div>
