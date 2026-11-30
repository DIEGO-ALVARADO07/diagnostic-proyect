<?php
// Componente de programas (ESE y CORHUILA): tarjetas paginadas con el promedio
// de cada programa; al hacer clic se abre su detalle. Lo llena
// shared/js/program-cards.js.
// Uso: renderProgramCards();
if (!function_exists('renderProgramCards')) {
    function renderProgramCards(): void { ?>
<section class="panel chart-card program-list-card" data-program-cards aria-label="Programas">
    <div class="chart-card-heading">
        <div><p class="eyebrow">COMPARACIÓN</p><h3>Programas</h3><p>Selecciona un programa para consultar su detalle.</p></div>
        <span class="chart-badge" data-program-page-label></span>
    </div>
    <div class="program-card-grid" data-program-bubbles aria-label="Programas disponibles"></div>
    <div class="empty-chart" data-empty-bubbles hidden>No hay programas con resultados para estos filtros.</div>
    <div class="chart-pagination" data-program-pagination>
        <button type="button" class="button button-secondary" data-program-prev>Anterior</button>
        <span data-program-pages></span>
        <button type="button" class="button button-secondary" data-program-next>Siguiente</button>
    </div>
</section>
<?php }
}
