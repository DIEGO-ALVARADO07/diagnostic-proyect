<?php
// Progreso por programa (roles, paso 3a): M1 → M2 → CORHUILA → M3.
//
// Vista general: cada programa en un periodo, con el promedio del archivo y el
// promedio estricto (los que debían presentar según matriculados y no lo
// hicieron cuentan 0). Detalle (?program=ID): el programa periodo a periodo,
// con su gráfica. Es la pantalla de inicio del decano y del director de
// programa: la API solo les devuelve sus programas. Lo llena js/main.js.
?>
<?php
// Qué es el promedio estricto: una métrica de este sistema, no de los archivos.
$notaEstricto = '<p class="programs-strict-note"><strong>¿Qué es el promedio «Estricto»?</strong> '
    . 'Es una métrica de este sistema, no viene en los archivos de ESE ni de CORHUILA. Es el promedio real del programa: '
    . 'cuenta con <strong>0</strong> a los estudiantes que debían presentar la prueba (según matriculados) y no lo hicieron. '
    . 'Muestra cuánto baja el resultado por quienes no presentan, para incentivar que todos los estudiantes presenten la prueba.</p>';
?>
<div class="dashboard-app programs-app"
     data-programs
     data-period="<?= h($_GET['period'] ?? '') ?>"
     data-program="<?= h($_GET['program'] ?? '') ?>"
     data-waiting-periods="<?= h(json_encode(periodosDeCarga())) ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">TRAZABILIDAD</p>
            <h1 data-programs-title>Progreso por programa</h1>
            <p data-programs-intro>Cada programa en las cuatro pruebas de la carrera: M1 → M2 → CORHUILA → M3.</p>
        </div>
        <span class="count-pill" data-programs-total>— programas</span>
    </section>

    <section class="panel dashboard-filters" aria-label="Filtros de programas" data-programs-filters>
        <div class="filter-heading">
            <div><p class="eyebrow">FILTROS</p><h2>Periodo y programa</h2></div>
            <button type="button" class="filter-reset" data-programs-reset>Volver al último periodo</button>
        </div>
        <div class="filter-controls">
            <label class="filter-field"><span>Año</span><select data-programs-year aria-label="Filtrar por año"></select></label>
            <label class="filter-field"><span>Periodo</span><select data-programs-semester aria-label="Filtrar por periodo del año"></select></label>
            <label class="filter-field"><span>Programa</span><span class="search-box"><span aria-hidden="true">⌕</span><input type="search" data-programs-search maxlength="120" autocomplete="off" placeholder="Buscar programa" aria-label="Buscar programa por nombre"></span></label>
        </div>
        <div class="applied-context" data-programs-context></div>
    </section>

    <section class="dashboard-status panel" data-programs-loading role="status">
        <span class="loading-spinner" aria-hidden="true"></span>
        <strong>Cargando el progreso…</strong>
        <p>Estamos consultando ESE, CORHUILA y matriculados.</p>
    </section>

    <section class="dashboard-status panel dashboard-error" data-programs-error hidden role="alert">
        <span class="status-symbol">!</span>
        <strong>No fue posible cargar el progreso</strong>
        <p data-programs-error-message>Verifica la conexión con la API e inténtalo nuevamente.</p>
        <button type="button" class="button button-secondary" data-programs-retry>Reintentar</button>
    </section>

    <section class="dashboard-status panel dashboard-no-import" data-programs-empty hidden>
        <span class="chart-icon" aria-hidden="true">▧</span>
        <h2 data-programs-empty-title>Aún no hay resultados cargados</h2>
        <p data-programs-empty-message>Estamos a la espera de que el director de currículo cargue los archivos de ESE y CORHUILA.</p>
        <?php if (tienePermiso('upload_excel')): ?>
            <a class="button button-primary" href="index.php?view=report" data-programs-upload>Importar Excel <span>→</span></a>
        <?php endif; ?>
    </section>

    <!-- Vista general: un periodo, todos los programas. -->
    <section class="panel module-panel programs-panel" data-programs-content hidden>
        <p class="programs-info" data-programs-enrollment></p>
        <?= $notaEstricto ?>
        <div class="table-wrap">
            <table class="programs-table">
                <thead><tr data-programs-head></tr></thead>
                <tbody data-programs-rows></tbody>
            </table>
        </div>
        <p class="programs-empty-search" data-programs-no-match hidden>Ningún programa coincide con la búsqueda.</p>
        <p class="dashboard-note" data-programs-note></p>
    </section>

    <!-- Detalle: un programa, periodo a periodo. -->
    <section class="panel module-panel programs-panel" data-program-detail hidden>
        <div class="program-detail-heading">
            <button type="button" class="button button-secondary" data-program-back>← Todos los programas</button>
            <a class="button button-primary" data-program-students href="index.php?view=student_trace">Ver sus estudiantes <span>→</span></a>
        </div>
        <?= $notaEstricto ?>
        <div class="program-chart-wrap">
            <svg class="program-chart" data-program-chart role="img"></svg>
            <p class="programs-empty-search" data-program-chart-empty hidden>Este programa todavía no tiene promedios para graficar.</p>
            <div class="program-chart-legend" data-program-legend></div>
        </div>
        <div class="table-wrap">
            <table class="programs-table">
                <thead><tr data-program-head></tr></thead>
                <tbody data-program-rows></tbody>
            </table>
        </div>
        <p class="dashboard-note" data-program-note></p>
    </section>
</div>
