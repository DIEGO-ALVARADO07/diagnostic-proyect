<?php
// Sistema → Consumo de servicios (roles, paso 5a). Solo con view_system.
//
// Cuánto se usa cada servicio de la API, cuánto tarda, cuántas veces falla y
// cuál necesita apoyo. La API mide cada petición y la guarda por hora. Lo
// llena js/usage.js.
?>
<div class="dashboard-app system-app" data-system-usage>
    <section class="module-heading">
        <div>
            <p class="eyebrow">SISTEMA</p>
            <h1>Consumo de servicios</h1>
            <p>Cuánto se usa cada parte de la API, cuánto tarda, cuántas veces falla y cuál necesita apoyo.</p>
        </div>
        <span class="count-pill" data-usage-since>—</span>
    </section>

    <section class="panel dashboard-filters" aria-label="Rango de tiempo">
        <div class="filter-heading">
            <div><p class="eyebrow">FILTROS</p><h2>Rango de tiempo</h2></div>
            <button type="button" class="filter-reset" data-usage-refresh>Actualizar</button>
        </div>
        <div class="filter-controls system-filter-controls">
            <label class="filter-field"><span>Mostrar</span>
                <select data-usage-range aria-label="Rango de tiempo">
                    <option value="24h">Últimas 24 horas</option>
                    <option value="7d">Últimos 7 días</option>
                    <option value="30d">Últimos 30 días</option>
                    <option value="90d">Últimos 90 días</option>
                </select>
            </label>
        </div>
    </section>

    <section class="dashboard-status panel" data-usage-loading role="status">
        <span class="loading-spinner" aria-hidden="true"></span>
        <strong>Cargando el consumo…</strong>
        <p>Estamos sumando las peticiones de la API.</p>
    </section>

    <section class="dashboard-status panel dashboard-error" data-usage-error hidden role="alert">
        <span class="status-symbol">!</span>
        <strong>No fue posible cargar el consumo</strong>
        <p data-usage-error-message>Verifica la conexión con la API e inténtalo nuevamente.</p>
        <button type="button" class="button button-secondary" data-usage-retry>Reintentar</button>
    </section>

    <div data-usage-content hidden>
        <div class="dashboard-kpis system-kpis">
            <article class="kpi-card"><span class="kpi-icon">⇅</span><div><span>Peticiones</span><strong data-usage-requests>—</strong><small data-usage-bytes>—</small></div></article>
            <article class="kpi-card"><span class="kpi-icon">◷</span><div><span>Tiempo medio</span><strong data-usage-average>—</strong><small>Por petición</small></div></article>
            <article class="kpi-card" data-usage-errors-card><span class="kpi-icon">!</span><div><span>Errores del servicio</span><strong data-usage-errors>—</strong><small data-usage-errors-note>Respuestas 5xx</small></div></article>
            <article class="kpi-card"><span class="kpi-icon">▲</span><div><span>Servicio más lento</span><strong class="system-kpi-text" data-usage-slowest>—</strong><small>Por su p95</small></div></article>
        </div>

        <section class="panel module-panel system-panel">
            <div class="chart-card-heading">
                <div><p class="eyebrow">CARGA</p><h3 data-usage-timeline-title>Peticiones por hora</h3><p>En rojo, las que terminaron en error del servicio (5xx).</p></div>
                <span class="chart-badge" data-usage-peak></span>
            </div>
            <div class="chart-scroll"><svg class="system-chart" data-usage-chart role="img"></svg></div>
            <p class="system-empty" data-usage-chart-empty hidden>Todavía no hay peticiones en este rango.</p>
        </section>

        <section class="panel module-panel system-panel">
            <div class="chart-card-heading">
                <div><p class="eyebrow">SERVICIOS</p><h3>Consumo por servicio</h3><p>Del más usado al menos usado. "Necesita apoyo" dice por qué.</p></div>
            </div>
            <div class="table-wrap">
                <table class="system-table">
                    <thead><tr>
                        <th>Servicio</th><th>Peticiones</th><th>Del total</th><th>Tiempo medio</th>
                        <th title="El 95 % de las peticiones tarda hasta este tiempo.">p95</th><th>Máximo</th>
                        <th>Errores 5xx</th><th title="Datos inválidos, sin permiso o no encontrado.">Rechazos 4xx</th>
                        <th>Datos enviados</th><th>Estado</th>
                    </tr></thead>
                    <tbody data-usage-services></tbody>
                </table>
            </div>
            <p class="system-empty" data-usage-services-empty hidden>Ningún servicio recibió peticiones en este rango.</p>
        </section>

        <div class="system-columns">
            <section class="panel module-panel system-panel">
                <div class="chart-card-heading">
                    <div><p class="eyebrow">RUTAS</p><h3>Las 10 más lentas</h3><p>Por su tiempo medio.</p></div>
                </div>
                <div class="table-wrap">
                    <table class="system-table system-table-compact">
                        <thead><tr><th>Ruta</th><th>Peticiones</th><th>Media</th><th>p95</th><th>Máximo</th></tr></thead>
                        <tbody data-usage-routes></tbody>
                    </table>
                </div>
            </section>
            <section class="panel module-panel system-panel">
                <div class="chart-card-heading">
                    <div><p class="eyebrow">ROLES</p><h3>Peticiones por rol</h3><p>Quién está usando la API.</p></div>
                </div>
                <div class="table-wrap">
                    <table class="system-table system-table-compact">
                        <thead><tr><th>Rol</th><th>Peticiones</th><th>Del total</th></tr></thead>
                        <tbody data-usage-roles></tbody>
                    </table>
                </div>
            </section>
        </div>

        <p class="dashboard-note" data-usage-note></p>
    </div>
</div>
