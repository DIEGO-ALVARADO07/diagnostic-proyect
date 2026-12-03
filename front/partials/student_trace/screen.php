<?php
// Trazabilidad por estudiante (roles, paso 3b). Lista de todos los estudiantes,
// como Progreso por programa: una fila por estudiante con su semestre actual y
// M1 → M2 → CORHUILA → M3, de 25 en 25 con flechas a los lados. Se filtra por
// nombre, documento o correo y por programa. Al abrir a uno (?student=ID) se
// ven sus pruebas una por una, cada una con su momento. El decano y el director
// de programa solo ven estudiantes de sus programas. Lo llena js/main.js.
?>
<div class="dashboard-app trace-app"
     data-trace
     data-student="<?= h($_GET['student'] ?? '') ?>"
     data-program="<?= h($_GET['program'] ?? '') ?>"
     data-search="<?= h($_GET['search'] ?? '') ?>"
     data-page="<?= h($_GET['page'] ?? '') ?>"
     data-year="<?= h($_GET['year'] ?? '') ?>"
     data-period="<?= h($_GET['period'] ?? '') ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">TRAZABILIDAD</p>
            <h1 data-trace-title>Por estudiante</h1>
            <p data-trace-intro>Cada estudiante en las cuatro pruebas de la carrera, hasta el semestre que cursa.</p>
        </div>
        <span class="count-pill" data-trace-total hidden></span>
    </section>

    <!-- Filtros de la lista -->
    <section class="panel dashboard-filters" data-trace-search-panel aria-label="Filtrar estudiantes">
        <div class="filter-heading">
            <div><p class="eyebrow">FILTROS</p><h2>Estudiante, programa y periodo</h2></div>
            <button type="button" class="filter-reset" data-trace-reset>Ver todos</button>
        </div>
        <div class="filter-controls trace-filter-controls">
            <label class="filter-field"><span>Buscar</span><span class="search-box"><span aria-hidden="true">⌕</span><input type="search" data-trace-query maxlength="120" autocomplete="off" placeholder="Nombre, documento o correo (3 letras o más)" aria-label="Buscar estudiante por nombre, documento o correo"></span></label>
            <label class="filter-field"><span>Programa</span><select data-trace-program-filter aria-label="Filtrar por programa"><option value="">Todos los programas</option></select></label>
            <label class="filter-field"><span>Año</span><select data-trace-year aria-label="Filtrar por año"><option value="">Todos los años</option></select></label>
            <label class="filter-field"><span>Periodo</span><select data-trace-semester aria-label="Filtrar por periodo del año"><option value="">Todo el año</option></select></label>
        </div>
    </section>

    <section class="panel module-panel programs-panel" data-trace-results hidden>
        <p class="trace-page-label" data-trace-page-label></p>
        <div class="trace-pager">
            <button type="button" class="trace-side-arrow" data-trace-prev aria-label="Página anterior" title="Página anterior">‹</button>
            <div class="table-wrap">
                <table class="programs-table trace-results">
                    <thead><tr data-trace-list-head></tr></thead>
                    <tbody data-trace-rows></tbody>
                </table>
            </div>
            <button type="button" class="trace-side-arrow" data-trace-next aria-label="Página siguiente" title="Página siguiente">›</button>
        </div>
        <p class="programs-empty-search" data-trace-no-match hidden>Ningún estudiante coincide con los filtros.</p>
        <p class="dashboard-note">Primero los de pruebas más recientes; con año o periodo, solo los que tienen alguna prueba en él. Semestre actual: el del archivo de matriculados más reciente. M1 = semestre 1, M2 = 4, CORHUILA = 5 y 6, M3 = 7. Pulsa un nombre para ver sus pruebas una por una.</p>
    </section>

    <section class="dashboard-status panel" data-trace-loading hidden role="status">
        <span class="loading-spinner" aria-hidden="true"></span>
        <strong>Cargando…</strong>
    </section>

    <section class="dashboard-status panel dashboard-error" data-trace-error hidden role="alert">
        <span class="status-symbol">!</span>
        <strong>No fue posible cargar la consulta</strong>
        <p data-trace-error-message>Verifica la conexión con la API e inténtalo nuevamente.</p>
        <button type="button" class="button button-secondary" data-trace-retry>Reintentar</button>
    </section>

    <!-- Detalle de un estudiante -->
    <div data-trace-detail hidden>
        <section class="panel module-panel trace-card">
            <div class="trace-card-top">
                <button type="button" class="button button-secondary" data-trace-back>← Volver a la lista</button>
            </div>
            <dl class="trace-facts">
                <div><dt>Documento</dt><dd data-trace-document>—</dd></div>
                <div><dt>Programa</dt><dd data-trace-program>—</dd></div>
                <div><dt>Semestre actual</dt><dd data-trace-semester>—</dd></div>
                <div><dt>Siguiente prueba</dt><dd data-trace-next>—</dd></div>
            </dl>
            <div class="trace-stages" data-trace-stages></div>
        </section>

        <section class="panel module-panel trace-panel">
            <div class="chart-card-heading"><div><p class="eyebrow">EVOLUCIÓN</p><h3>Promedio en cada prueba</h3></div></div>
            <div class="program-chart-wrap">
                <svg class="program-chart" data-trace-chart role="img"></svg>
                <p class="programs-empty-search" data-trace-chart-empty hidden>No presentó ninguna prueba con puntajes.</p>
            </div>
            <div class="table-wrap">
                <table class="programs-table trace-evaluations">
                    <thead><tr data-trace-head></tr></thead>
                    <tbody data-trace-evaluations></tbody>
                </table>
            </div>
            <p class="dashboard-note">El momento es de cada evaluación. El semestre es el que trae la prueba o, si no lo trae, el de matriculados de ese periodo.</p>
        </section>
    </div>
</div>
