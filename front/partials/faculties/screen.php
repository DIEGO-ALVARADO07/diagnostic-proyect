<?php
// Facultades (solo superadmin): sus programas y sus decanos. Lo llena js/main.js.
?>
<div data-admin-faculties data-csrf-token="<?= h($csrfToken) ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">SEGURIDAD</p>
            <h1>Facultades</h1>
            <p>Agrupa los programas por facultad. Cada decano verá los programas de sus facultades. Un programa pertenece a una sola facultad.</p>
        </div>
        <button type="button" class="button button-primary" data-create><span>＋</span> Crear facultad</button>
    </section>

    <section class="panel module-panel">
        <div class="list-summary">
            <div><strong data-count="faculties">—</strong><span>facultades activas</span></div>
            <div><strong data-count="assigned">—</strong><span>programas con facultad</span></div>
            <div><strong data-count="free">—</strong><span>programas sin facultad</span></div>
        </div>

        <div class="admin-tabs" role="tablist">
            <button type="button" class="admin-tab is-active" data-tab="active" role="tab">Activas</button>
            <button type="button" class="admin-tab" data-tab="inactive" role="tab">Desactivadas <span class="admin-count" data-count-tab>0</span></button>
        </div>
        <p class="admin-status" data-status role="status" aria-live="polite"></p>

        <div data-panel="active">
            <div class="table-wrap">
                <table class="admin-table">
                    <thead><tr><th>FACULTAD</th><th>PROGRAMAS</th><th>DECANOS</th><th></th></tr></thead>
                    <tbody data-rows="active"><tr><td colspan="4" class="admin-loading">Cargando facultades…</td></tr></tbody>
                </table>
            </div>
        </div>
        <div data-panel="inactive" hidden>
            <div class="table-wrap">
                <table class="admin-table">
                    <thead><tr><th>FACULTAD</th><th>PROGRAMAS</th><th>DECANOS</th><th>DESACTIVADA</th><th></th></tr></thead>
                    <tbody data-rows="inactive"></tbody>
                </table>
            </div>
        </div>
        <p class="table-footnote">Una facultad desactivada conserva sus programas. Solo se elimina para siempre si no tiene decanos; entonces sus programas quedan sin facultad.</p>
    </section>
</div>
