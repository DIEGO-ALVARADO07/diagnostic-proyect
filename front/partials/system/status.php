<?php
// Sistema → Estado del sistema (roles, paso 5a). Solo con view_system.
//
// Cómo está todo en este momento: el proceso de la API, el servidor, MySQL,
// la caché del dashboard, el correo y el registro de consumo. Se actualiza
// solo cada 30 segundos. Lo llena js/status.js.
?>
<div class="dashboard-app system-app" data-system-status>
    <section class="module-heading">
        <div>
            <p class="eyebrow">SISTEMA</p>
            <h1>Estado del sistema</h1>
            <p>Cómo están la API, el servidor, la base de datos, la caché y el correo en este momento.</p>
        </div>
        <span class="count-pill" data-status-updated>—</span>
    </section>

    <section class="dashboard-status panel" data-status-loading role="status">
        <span class="loading-spinner" aria-hidden="true"></span>
        <strong>Revisando el sistema…</strong>
        <p>Estamos midiendo el procesador, la memoria y la base de datos.</p>
    </section>

    <section class="dashboard-status panel dashboard-error" data-status-error hidden role="alert">
        <span class="status-symbol">!</span>
        <strong>No fue posible revisar el sistema</strong>
        <p data-status-error-message>Verifica la conexión con la API e inténtalo nuevamente.</p>
        <button type="button" class="button button-secondary" data-status-retry>Reintentar</button>
    </section>

    <div data-status-content hidden>
        <section class="system-alerts" data-status-alerts aria-live="polite"></section>

        <div class="dashboard-kpis system-kpis">
            <article class="kpi-card"><span class="kpi-icon">⌁</span><div><span>Procesador del servidor</span><strong data-status-cpu>—</strong><small data-status-cpu-note>—</small></div></article>
            <article class="kpi-card"><span class="kpi-icon">▤</span><div><span>Memoria del servidor</span><strong data-status-memory>—</strong><small data-status-memory-note>—</small></div></article>
            <article class="kpi-card"><span class="kpi-icon">◫</span><div><span>Disco libre</span><strong data-status-disk>—</strong><small data-status-disk-note>—</small></div></article>
            <article class="kpi-card"><span class="kpi-icon">⛁</span><div><span>Base de datos</span><strong data-status-db>—</strong><small data-status-db-note>—</small></div></article>
        </div>

        <div class="system-columns">
            <section class="panel module-panel system-panel">
                <div class="chart-card-heading"><div><p class="eyebrow">API</p><h3>Proceso de la API</h3></div></div>
                <dl class="system-facts" data-status-api></dl>
            </section>
            <section class="panel module-panel system-panel">
                <div class="chart-card-heading"><div><p class="eyebrow">BASE DE DATOS</p><h3>MySQL</h3></div></div>
                <dl class="system-facts" data-status-database></dl>
            </section>
            <section class="panel module-panel system-panel">
                <div class="chart-card-heading"><div><p class="eyebrow">CACHÉ</p><h3>Datos del dashboard en memoria</h3><p>Evita volver a leer de la base los archivos ya cargados.</p></div></div>
                <dl class="system-facts" data-status-cache></dl>
            </section>
            <section class="panel module-panel system-panel">
                <div class="chart-card-heading"><div><p class="eyebrow">CORREO</p><h3>Envío de códigos</h3><p>Los códigos para cambiar la contraseña.</p></div></div>
                <dl class="system-facts" data-status-mail></dl>
            </section>
        </div>

        <section class="panel module-panel system-panel">
            <div class="chart-card-heading"><div><p class="eyebrow">TABLAS</p><h3>Las 10 tablas más grandes</h3><p>Filas aproximadas (MySQL las estima) y espacio con sus índices.</p></div><span class="chart-badge" data-status-db-size></span></div>
            <div class="table-wrap">
                <table class="system-table system-table-compact">
                    <thead><tr><th>Tabla</th><th>Filas</th><th>Tamaño</th></tr></thead>
                    <tbody data-status-tables></tbody>
                </table>
            </div>
        </section>

        <section class="panel module-panel system-panel">
            <div class="chart-card-heading"><div><p class="eyebrow">REGISTRO</p><h3>Registro de consumo</h3><p>Lo que alimenta "Consumo de servicios".</p></div></div>
            <dl class="system-facts system-facts-wide" data-status-metrics></dl>
        </section>
    </div>
</div>
