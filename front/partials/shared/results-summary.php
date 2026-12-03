<?php
// Componente de resumen (ESE y CORHUILA): 4 indicadores y la gráfica
// "Promedio por competencia". Lo llena shared/js/results-summary.js.
// Uso: renderResultsSummary('ese', 'ESE');
if (!function_exists('renderResultsSummary')) {
    function renderResultsSummary(string $key, string $title): void { ?>
<section class="panel results-summary" data-summary="<?= h($key) ?>" aria-label="Resumen de <?= h($title) ?>">
    <header class="results-summary-heading">
        <p class="eyebrow"><?= h($title) ?></p>
        <h2 data-summary-title><?= h($title) ?></h2>
        <p class="results-summary-file" data-summary-file></p>
    </header>
    <div class="dashboard-kpis results-summary-kpis">
        <article class="kpi-card"><span class="kpi-icon">▥</span><div><span>Promedio general</span><strong data-summary-average>—</strong><small>4 competencias comunes</small></div></article>
        <article class="kpi-card"><span class="kpi-icon">▤</span><div><span>Nivel promedio</span><strong data-summary-level>—</strong><small>Escala N1 a N4</small></div></article>
        <article class="kpi-card"><span class="kpi-icon">✓</span><div><span>Presentaron</span><strong data-summary-presented>—</strong><small data-summary-enabled>de — habilitados</small></div></article>
        <article class="kpi-card kpi-card-missing"><span class="kpi-icon">!</span><div><span>Faltaron por presentar</span><strong data-summary-missing>—</strong><small data-summary-missing-note>Habilitados que no presentaron</small></div></article>
    </div>
    <div class="chart-card-heading">
        <div><p class="eyebrow">COMPETENCIAS</p><h3>Promedio por competencia</h3></div>
        <span class="chart-badge" data-summary-weakest></span>
    </div>
    <div class="chart-scroll"><svg class="dashboard-chart competency-chart" data-summary-chart role="img"></svg></div>
    <div class="empty-chart" data-summary-chart-empty hidden>No hay resultados por competencia con estos filtros.</div>
</section>
<?php }
}
