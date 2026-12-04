<?php
// Sistema → Auditoría (roles, paso 5b). Solo con view_audit.
//
// Quién hizo qué, cuándo, desde qué equipo y qué cambió: inicios de sesión,
// códigos de contraseña y todo lo que cambia datos. Lo llena js/audit.js.
?>
<div class="dashboard-app system-app" data-system-audit>
    <section class="module-heading">
        <div>
            <p class="eyebrow">SISTEMA</p>
            <h1>Auditoría</h1>
            <p>Quién hizo qué, cuándo, desde qué equipo y qué cambió.</p>
        </div>
        <span class="count-pill" data-audit-since>—</span>
    </section>

    <section class="dashboard-status panel" data-audit-loading role="status">
        <span class="loading-spinner" aria-hidden="true"></span>
        <strong>Cargando la auditoría…</strong>
        <p>Estamos leyendo el registro de acciones.</p>
    </section>

    <section class="dashboard-status panel dashboard-error" data-audit-error hidden role="alert">
        <span class="status-symbol">!</span>
        <strong>No fue posible cargar la auditoría</strong>
        <p data-audit-error-message>Verifica la conexión con la API e inténtalo nuevamente.</p>
        <button type="button" class="button button-secondary" data-audit-retry>Reintentar</button>
    </section>

    <div data-audit-content hidden>
        <div class="system-alerts system-alerts-warn" data-audit-bursts hidden role="status"></div>

        <div class="dashboard-kpis system-kpis">
            <article class="kpi-card"><span class="kpi-icon">≣</span><div><span>Acciones</span><strong data-audit-events>—</strong><small>En las últimas 24 horas</small></div></article>
            <article class="kpi-card" data-audit-failed-card><span class="kpi-icon">!</span><div><span>Fallidas</span><strong data-audit-failed>—</strong><small data-audit-failed-note>En las últimas 24 horas</small></div></article>
            <article class="kpi-card"><span class="kpi-icon">◔</span><div><span>Cuenta más activa</span><strong class="system-kpi-text" data-audit-active>—</strong><small data-audit-active-note>Últimos 7 días</small></div></article>
            <article class="kpi-card"><span class="kpi-icon">◷</span><div><span>Registro desde</span><strong class="system-kpi-text" data-audit-oldest>—</strong><small data-audit-retention>—</small></div></article>
        </div>

        <section class="panel dashboard-filters" aria-label="Filtros de la auditoría">
            <div class="filter-heading">
                <div><p class="eyebrow">FILTROS</p><h2>Buscar acciones</h2></div>
                <div class="system-filter-actions">
                    <button type="button" class="filter-reset" data-audit-clear>Limpiar filtros</button>
                    <button type="button" class="filter-reset" data-audit-refresh>Actualizar</button>
                </div>
            </div>
            <div class="filter-controls audit-filter-controls">
                <label class="filter-field"><span>Desde</span><input type="date" data-audit-from aria-label="Desde el día"></label>
                <label class="filter-field"><span>Hasta</span><input type="date" data-audit-to aria-label="Hasta el día"></label>
                <label class="filter-field"><span>Persona</span><select data-audit-actor aria-label="Persona"></select></label>
                <label class="filter-field"><span>Módulo</span><select data-audit-module aria-label="Módulo"></select></label>
                <label class="filter-field"><span>Acción</span><select data-audit-action aria-label="Acción"></select></label>
                <label class="filter-field"><span>Buscar</span>
                    <span class="search-box"><span aria-hidden="true">⌕</span><input type="search" data-audit-text maxlength="100" autocomplete="off" placeholder="Usuario, nombre, sobre qué o IP" aria-label="Buscar por usuario, nombre, sobre qué o IP"></span>
                </label>
                <label class="audit-check"><input type="checkbox" data-audit-failed-only> Solo fallidas</label>
            </div>
        </section>

        <section class="panel module-panel system-panel">
            <div class="chart-card-heading">
                <div><p class="eyebrow">REGISTRO</p><h3>Acciones</h3><p>De la más reciente a la más antigua. "Ver detalle" muestra qué cambió.</p></div>
                <span class="chart-badge" data-audit-total></span>
            </div>
            <div class="students-status" data-audit-list-loading hidden role="status">
                <span class="loading-spinner" aria-hidden="true"></span>
                <strong>Buscando…</strong>
            </div>
            <div class="table-wrap" data-audit-table>
                <table class="system-table audit-table">
                    <thead><tr>
                        <th>Fecha</th><th>Quién</th><th>Qué hizo</th><th>Sobre qué</th>
                        <th>Resultado</th><th>Desde</th><th><span class="system-sr-only">Detalle</span></th>
                    </tr></thead>
                    <tbody data-audit-rows></tbody>
                </table>
            </div>
            <p class="system-empty" data-audit-empty hidden>No hay acciones con estos filtros.</p>
            <div class="chart-pagination student-pagination" data-audit-pagination hidden>
                <button type="button" class="button button-secondary" data-audit-prev>← Anterior</button>
                <span data-audit-page></span>
                <button type="button" class="button button-secondary" data-audit-next>Siguiente →</button>
            </div>
        </section>

        <p class="dashboard-note" data-audit-note></p>
    </div>
</div>
