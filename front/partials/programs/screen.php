<?php
// Programas (roles, paso 2): resultados de ESE y CORHUILA de cada programa en
// un periodo. Es la pantalla de inicio del decano y del director de programa:
// la API solo les devuelve sus programas (GET /excel/dashboard/compare con su
// alcance). En el paso 3 se agregan la trazabilidad por momento y el promedio
// estricto. Lo llena js/main.js.
?>
<div class="dashboard-app programs-app"
     data-programs
     data-period="<?= h($_GET['period'] ?? '') ?>"
     data-moment="<?= h($_GET['moment'] ?? '') ?>">
    <section class="module-heading">
        <div>
            <p class="eyebrow">MANEJO ESTUDIANTIL</p>
            <h1>Programas</h1>
            <p data-programs-intro>Resultados de ESE y CORHUILA de cada programa en el periodo.</p>
        </div>
        <span class="count-pill" data-programs-total>— programas</span>
    </section>

    <section class="panel dashboard-filters" aria-label="Filtros de programas" data-programs-filters>
        <div class="filter-heading">
            <div><p class="eyebrow">FILTROS</p><h2>Periodo y programa</h2></div>
            <button type="button" class="filter-reset" data-programs-reset>Volver al último periodo</button>
        </div>
        <div class="filter-controls filter-controls-4">
            <label class="filter-field"><span>Año</span><select data-programs-year aria-label="Filtrar por año"></select></label>
            <label class="filter-field"><span>Periodo</span><select data-programs-semester aria-label="Filtrar por periodo del año"></select></label>
            <label class="filter-field"><span>Momento (solo ESE)</span><select data-programs-moment aria-label="Filtrar ESE por momento"><option value="">Todos</option></select></label>
            <label class="filter-field"><span>Programa</span><span class="search-box"><span aria-hidden="true">⌕</span><input type="search" data-programs-search maxlength="120" autocomplete="off" placeholder="Buscar programa" aria-label="Buscar programa por nombre"></span></label>
        </div>
        <div class="applied-context" data-programs-context></div>
    </section>

    <section class="dashboard-status panel" data-programs-loading role="status">
        <span class="loading-spinner" aria-hidden="true"></span>
        <strong>Cargando programas…</strong>
        <p>Estamos consultando ESE y CORHUILA.</p>
    </section>

    <section class="dashboard-status panel dashboard-error" data-programs-error hidden role="alert">
        <span class="status-symbol">!</span>
        <strong>No fue posible cargar los programas</strong>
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

    <section class="panel module-panel programs-panel" data-programs-content hidden>
        <p class="programs-waiting" data-programs-waiting hidden></p>
        <div class="table-wrap">
            <table class="programs-table">
                <thead>
                    <tr class="programs-group-row">
                        <th rowspan="2">PROGRAMA</th>
                        <th colspan="3" class="programs-group programs-group-ese">ESE</th>
                        <th colspan="3" class="programs-group programs-group-corhuila">CORHUILA</th>
                    </tr>
                    <tr>
                        <th title="Promedio de los puntajes de las 4 competencias comunes">PROMEDIO</th>
                        <th title="Nivel promedio, de 1 a 4">NIVEL</th>
                        <th title="Presentaron la prueba, del total de registros">PRESENTARON</th>
                        <th title="Promedio de los puntajes de las 4 competencias comunes">PROMEDIO</th>
                        <th title="Nivel promedio, de 1 a 4">NIVEL</th>
                        <th title="Presentaron la prueba, del total de registros">PRESENTARON</th>
                    </tr>
                </thead>
                <tbody data-programs-rows></tbody>
            </table>
        </div>
        <p class="programs-empty-search" data-programs-no-match hidden>Ningún programa coincide con la búsqueda.</p>
        <p class="dashboard-note" data-programs-note></p>
    </section>
</div>
