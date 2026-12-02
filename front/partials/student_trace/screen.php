<?php
// Trazabilidad por estudiante (roles, paso 3b). Buscar por nombre, documento o
// correo (o ver los de un programa: ?program=ID) y abrir a un estudiante
// (?student=ID): su semestre actual, las etapas M1 → M2 → CORHUILA → M3 y sus
// pruebas una por una, cada una con su momento. El decano y el director de
// programa solo encuentran estudiantes de sus programas. Lo llena js/main.js.
?>
<div class="dashboard-app trace-app"
     data-trace
     data-student="<?= h($_GET['student'] ?? '') ?>"
     data-program="<?= h($_GET['program'] ?? '') ?>"
     data-search="<?= h($_GET['search'] ?? '') ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">TRAZABILIDAD</p>
            <h1 data-trace-title>Por estudiante</h1>
            <p data-trace-intro>Busca a un estudiante para ver cuánto sacó en cada prueba hasta el semestre que cursa.</p>
        </div>
        <span class="count-pill" data-trace-total hidden></span>
    </section>

    <!-- Búsqueda -->
    <section class="panel dashboard-filters" data-trace-search-panel aria-label="Buscar estudiante">
        <div class="filter-heading">
            <div><p class="eyebrow">BUSCAR</p><h2 data-trace-search-title>Estudiante</h2></div>
            <a class="filter-reset" data-trace-clear-program href="index.php?view=student_trace" hidden>Quitar el filtro de programa</a>
        </div>
        <label class="search-box trace-search">
            <span aria-hidden="true">⌕</span>
            <input type="search" data-trace-query maxlength="120" autocomplete="off" placeholder="Nombre, documento o correo (3 letras o más)" aria-label="Buscar estudiante por nombre, documento o correo">
        </label>
        <p class="trace-hint" data-trace-hint>Escribe al menos 3 letras del nombre, el documento o el correo.</p>
    </section>

    <section class="panel module-panel programs-panel" data-trace-results hidden>
        <div class="table-wrap">
            <table class="programs-table trace-results">
                <thead><tr><th>ESTUDIANTE</th><th>DOCUMENTO</th><th>PROGRAMA</th><th>PRUEBAS</th><th>LA MÁS RECIENTE</th></tr></thead>
                <tbody data-trace-rows></tbody>
            </table>
        </div>
        <p class="programs-empty-search" data-trace-no-match hidden>Ningún estudiante coincide con la búsqueda.</p>
        <p class="programs-empty-search" data-trace-truncated hidden></p>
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
                <button type="button" class="button button-secondary" data-trace-back>← Volver a la búsqueda</button>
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
