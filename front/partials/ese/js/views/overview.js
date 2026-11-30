// Vista global: resumen con gráfica por competencia y tarjetas de programas
// (componentes compartidos con CORHUILA).

import { renderProgramCards } from '../../../shared/js/program-cards.js';
import { renderResultsSummary } from '../../../shared/js/results-summary.js';
import { configureFilters } from '../filters.js';
import { selectedMetric, selectedMetricLabel } from '../metrics.js';
import { updateUrl } from '../state.js';

/** "Periodo 2026-2 · Momento 2", o "Año 2026 · todos los momentos". */
function summaryContext(state) {
    const scope = state.period ? 'Periodo ' + state.period : 'Año ' + state.year;
    return scope + ' · ' + (state.moment ? 'Momento ' + state.moment : 'Todos los momentos');
}

export function renderOverview(ctx, overview) {
    const { state } = ctx;
    state.overview = overview;
    state.filters = overview.filters || state.filters;
    configureFilters(ctx, overview);

    renderResultsSummary(ctx.summary, {
        title: 'ESE',
        file: summaryContext(state),
        metrics: overview.kpis,
        subject: state.subject
    });

    const page = renderProgramCards(ctx.programCards, overview.programs || [], {
        page: state.page,
        label: selectedMetricLabel(state),
        valueOf: (program) => selectedMetric(state, program.metrics),
        onOpen: (program) => ctx.actions.openProgram(program.program_id)
    });
    if (page !== state.page) {
        state.page = page;
        updateUrl(state, true);
    }
}
