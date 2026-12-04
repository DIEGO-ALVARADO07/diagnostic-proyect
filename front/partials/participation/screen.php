<?php
// Participación: por programa, cuántos debían presentar ESE y CORHUILA según
// matriculados, cuántos lo hicieron, cuántos faltan y el porcentaje, en una
// sola gráfica. Al elegir un programa se abre su Progreso por programa y, desde
// ahí, sus estudiantes. Lo llena js/main.js con GET /excel/dashboard/participation.
?>
<div class="dashboard-app participation-app"
     data-participation
     data-period="<?= h($_GET['period'] ?? '') ?>"
     data-test="<?= h($_GET['test'] ?? '') ?>"
     data-waiting-periods="<?= h(json_encode(periodosDeCarga())) ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">REPORTE GENERAL</p>
            <h1>Participación por programa</h1>
            <p>Cuántos estudiantes debían presentar ESE y CORHUILA, cuántos lo hicieron y cuántos faltan.</p>
        </div>
        <span class="count-pill" data-participation-count>— programas</span>
    </section>

    <section class="dashboard-status panel" data-participation-loading role="status">
        <span class="loading-spinner" aria-hidden="true"></span>
        <strong>Cargando la participación…</strong>
        <p>Estamos consultando ESE, CORHUILA y matriculados.</p>
    </section>

    <section class="dashboard-status panel dashboard-error" data-participation-error hidden role="alert">
        <span class="status-symbol">!</span>
        <strong>No fue posible cargar la participación</strong>
        <p data-participation-error-message>Verifica la conexión con la API e inténtalo nuevamente.</p>
        <button type="button" class="button button-secondary" data-participation-retry>Reintentar</button>
    </section>

    <section class="dashboard-status panel dashboard-no-import" data-participation-empty hidden>
        <span class="chart-icon" aria-hidden="true">▤</span>
        <h2 data-participation-empty-title>Aún no hay resultados cargados</h2>
        <p data-participation-empty-message>Estamos a la espera de que el director de currículo cargue los archivos de ESE y CORHUILA.</p>
        <?php if (tienePermiso('upload_excel')): ?>
            <a class="button button-primary" href="index.php?view=report" data-participation-upload>Importar Excel <span>→</span></a>
        <?php endif; ?>
        <?php if (tienePermiso('manage_enrollment')): ?>
            <a class="button button-primary" href="index.php?view=enrollment" data-participation-enrollment hidden>Subir matriculados <span>→</span></a>
        <?php endif; ?>
    </section>

    <div data-participation-content hidden>
        <section class="panel participation-toolbar" aria-label="Periodo y prueba">
            <label class="filter-field participation-period" data-participation-period-field hidden><span>Periodo</span><select data-participation-period aria-label="Elegir el periodo"></select></label>
            <div class="filter-field participation-period" data-participation-period-fixed hidden>
                <span>Periodo</span>
                <strong class="participation-period-value" data-participation-period-value>—</strong>
            </div>
            <div class="participation-tests" role="group" aria-label="Prueba" data-participation-tests></div>
        </section>

        <section class="dashboard-kpis" aria-label="Totales del periodo">
            <article class="kpi-card"><span class="kpi-icon" aria-hidden="true">♙</span><div><span>Debían presentar</span><strong data-kpi-expected>—</strong><small>según matriculados</small></div></article>
            <article class="kpi-card"><span class="kpi-icon" aria-hidden="true">✓</span><div><span>Presentaron</span><strong data-kpi-presented>—</strong><small data-kpi-outside></small></div></article>
            <article class="kpi-card kpi-card-missing"><span class="kpi-icon" aria-hidden="true">!</span><div><span>Faltan</span><strong data-kpi-missing>—</strong><small>debían y no presentaron</small></div></article>
            <article class="kpi-card"><span class="kpi-icon" aria-hidden="true">%</span><div><span>Participación institucional</span><strong data-kpi-rate>—</strong><small data-kpi-status></small></div></article>
        </section>

        <section class="panel participation-panel">
            <div class="chart-card-heading">
                <div>
                    <p class="eyebrow" data-participation-chart-eyebrow>TODAS LAS PRUEBAS</p>
                    <h3>% de participación por programa</h3>
                    <p data-participation-chart-help>Clic en un programa para ver su progreso y, desde ahí, sus estudiantes.</p>
                </div>
                <div class="participation-legend" aria-label="Estados">
                    <span><i class="participation-dot is-cumple"></i>Cumple · <span data-legend-goal>80</span> % o más</span>
                    <span><i class="participation-dot is-en_riesgo"></i>En riesgo</span>
                    <span><i class="participation-dot is-critico"></i>Crítico · menos de <span data-legend-critical>60</span> %</span>
                    <span><i class="participation-goal-mark"></i>Meta</span>
                </div>
            </div>
            <p class="programs-info" data-participation-info></p>
            <div class="participation-bars" data-participation-bars></div>
        </section>

        <section class="panel participation-panel">
            <div class="chart-card-heading">
                <div>
                    <p class="eyebrow">AVANCE POR PROGRAMA</p>
                    <h3>Debían presentar, presentaron y faltan</h3>
                    <p>Las columnas M1, M2, CORHUILA y M3 muestran el % de cada prueba.</p>
                </div>
            </div>
            <div class="table-wrap">
                <table class="participation-table">
                    <thead><tr data-participation-head></tr></thead>
                    <tbody data-participation-rows></tbody>
                    <tfoot data-participation-total></tfoot>
                </table>
            </div>
            <p class="dashboard-note" data-participation-note></p>
        </section>
    </div>
</div>
