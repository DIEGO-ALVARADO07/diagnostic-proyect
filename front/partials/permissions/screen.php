<?php
// Permisos (solo superadmin): los del sistema y los propios. Lo llena js/main.js.
?>
<div data-admin-permissions data-csrf-token="<?= h($csrfToken) ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">SEGURIDAD</p>
            <h1>Permisos</h1>
            <p>Lo que cada rol puede hacer. Los permisos del sistema los revisa la API en cada pantalla: se pueden renombrar, pero no desactivar.</p>
        </div>
        <button type="button" class="button button-primary" data-create><span>＋</span> Crear permiso</button>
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
                    <thead><tr><th>PERMISO</th><th>CÓDIGO</th><th>GRUPO</th><th>ROLES QUE LO TIENEN</th><th></th></tr></thead>
                    <tbody data-rows="active"><tr><td colspan="5" class="admin-loading">Cargando permisos…</td></tr></tbody>
                </table>
            </div>
        </div>
        <div data-panel="inactive" hidden>
            <div class="table-wrap">
                <table class="admin-table">
                    <thead><tr><th>PERMISO</th><th>CÓDIGO</th><th>ROLES QUE LO TIENEN</th><th>DESACTIVADO</th><th></th></tr></thead>
                    <tbody data-rows="inactive"></tbody>
                </table>
            </div>
        </div>
        <p class="table-footnote">Un permiso propio solo se elimina si está desactivado y ningún rol lo tiene. Los permisos se asignan en Seguridad → Roles.</p>
    </section>
</div>
