// Filtros de ESE sobre el componente compartido (shared/js/filters-panel.js).
//
// Como en el dashboard: Año → Periodo del año → Momento, en cascada. No hay
// "Todos los años"; al entrar se ve el periodo más reciente y, para el
// histórico, se elige otro año o "Todo el año".

import {
    competencyOptions,
    describeFilters,
    fillMoments,
    fillPeriods,
    fillSubjects,
    fillYears,
    latestPeriodOf as latestOfPeriods,
    periodsOfYear,
    subjectLabel
} from '../../shared/js/filters-panel.js';

/** Año más reciente de la carga de ESE, como texto ('' si no hay años). */
export function latestYear(filters) {
    const years = filters && Array.isArray(filters.years) ? filters.years : [];
    return years.length ? String(Math.max.apply(null, years)) : '';
}

/** Periodo más reciente del año ('' si el año no tiene periodos). */
export function latestPeriodOf(filters, year) {
    return latestOfPeriods(filters && filters.periods, year);
}

/** Momentos del periodo; con "Todo el año", los de todos sus periodos. */
function momentsFor(filters, year, period) {
    const byPeriod = (filters && filters.moments_by_period) || {};
    const periods = period ? [period] : periodsOfYear(filters && filters.periods, year);
    const moments = new Set();
    periods.forEach((item) => (byPeriod[item] || []).forEach((moment) => moments.add(moment)));
    return Array.from(moments).sort((a, b) => a - b);
}

/** Llena Periodo y Momento según el año; lo que no aplica vuelve a "Todo el año" / "Todos". */
export function refreshPeriodOptions(ctx) {
    const { state, elements } = ctx;
    const periods = state.filters && state.filters.periods;
    state.period = fillPeriods(elements.periodFilter, periods, state.year, state.period, 'Todo el año');
    state.moment = fillMoments(elements.momentFilter, momentsFor(state.filters, state.year, state.period), state.moment);
}

export function configureFilters(ctx, overview) {
    const { state, elements } = ctx;
    state.filters = overview.filters || state.filters;
    // Sin opción "Todos": si el año no aplica, queda el más reciente.
    state.year = fillYears(elements.yearFilter, (state.filters && state.filters.years) || [], state.year);
    refreshPeriodOptions(ctx);

    const competencies = competencyOptions(overview.kpis || overview.metrics);
    if (competencies.length) {
        state.competencyOptions = competencies;
    }
    state.subject = fillSubjects(elements.subjectFilter, state.competencyOptions, state.subject);
    updateFilterContext(ctx);
}

export function updateFilterContext(ctx) {
    const { state, filterPanel } = ctx;
    describeFilters(filterPanel, {
        year: state.year,
        period: state.period,
        momentText: state.moment ? 'Momento ' + state.moment : 'Todos los momentos',
        subjectText: subjectLabel(state.competencyOptions, state.subject)
    });
}
