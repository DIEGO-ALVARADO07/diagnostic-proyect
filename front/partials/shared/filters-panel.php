<?php
// Componente de filtros (ESE y CORHUILA): Año → Periodo → Momento y Asignatura.
// Lo llena shared/js/filters-panel.js; cada módulo decide qué opciones ofrece.
// Uso: renderFiltersPanel('CONSULTA HISTÓRICA', 'Filtros de ESE');
if (!function_exists('renderFiltersPanel')) {
    function renderFiltersPanel(string $eyebrow, string $ariaLabel): void { ?>
<section class="dashboard-filters panel" aria-label="<?= h($ariaLabel) ?>">
    <div class="filter-heading">
        <div><p class="eyebrow"><?= h($eyebrow) ?></p><h2>Filtros</h2></div>
        <button type="button" class="filter-reset" data-reset-filters>Restablecer</button>
    </div>
    <div class="filter-controls filter-controls-4">
        <label class="filter-field"><span>Año</span><select data-filter-year aria-label="Filtrar por año"></select></label>
        <label class="filter-field"><span>Periodo</span><select data-filter-period aria-label="Filtrar por periodo del año"></select></label>
        <label class="filter-field"><span>Momento</span><select data-filter-moment aria-label="Filtrar por momento"></select></label>
        <label class="filter-field"><span>Asignatura</span><select data-filter-subject aria-label="Filtrar por asignatura"></select></label>
    </div>
    <div class="applied-context" data-filter-context></div>
</section>
<?php }
}
