// Componente de filtros (plantilla: shared/filters-panel.php), común a ESE y CORHUILA.
//
// Año → Periodo → Momento y Asignatura. Cada `fill*` llena un select y
// devuelve el valor que quedó elegido: si el pedido ya no existe, el select
// cae en su primera opción y el módulo actualiza su estado con lo devuelto.
// La Asignatura no pide datos: solo cambia qué promedio se resalta.

import { populateSelect } from './dom.js';

export const GLOBAL_SUBJECT = 'global';

export function filterElements(root) {
    return {
        year: root.querySelector('[data-filter-year]'),
        period: root.querySelector('[data-filter-period]'),
        moment: root.querySelector('[data-filter-moment]'),
        subject: root.querySelector('[data-filter-subject]'),
        reset: root.querySelector('[data-reset-filters]'),
        context: root.querySelector('[data-filter-context]')
    };
}

/** Periodos (AAAA-S) del año, el más reciente primero. */
export function periodsOfYear(periods, year) {
    return (periods || []).filter((period) => period.startsWith(year + '-')).sort().reverse();
}

/** Periodo más reciente del año ('' si el año no tiene periodos). */
export function latestPeriodOf(periods, year) {
    return periodsOfYear(periods, year)[0] || '';
}

/** Años (como texto) de una lista de periodos AAAA-S, el más reciente primero. */
export function yearsOfPeriods(periods) {
    return Array.from(new Set((periods || []).map((period) => period.slice(0, 4)))).sort().reverse();
}

/** Sin opción "Todos": si el año pedido no existe queda el más reciente. */
export function fillYears(select, years, selected) {
    const options = years
        .map(String)
        .sort()
        .reverse()
        .map((year) => ({ value: year, label: year }));
    populateSelect(select, options, String(selected || ''), null);
    return select.value;
}

/** Con `allYearLabel` ofrece también el año completo (valor ''); con null, solo periodos. */
export function fillPeriods(select, periods, year, selected, allYearLabel) {
    const options = periodsOfYear(periods, year).map((period) => ({
        value: period,
        label: 'Periodo ' + period.slice(-1) + ' (' + period + ')'
    }));
    populateSelect(select, options, selected || '', allYearLabel);
    return select.value;
}

/**
 * Momentos del periodo con "Todos" al inicio. Con `lockedLabel` (CORHUILA,
 * que tiene un solo momento) queda una única opción fija y deshabilitada,
 * para no ofrecer filtros que no cambian nada.
 */
export function fillMoments(select, moments, selected, lockedLabel) {
    if (lockedLabel) {
        populateSelect(select, [], '', lockedLabel);
        select.disabled = true;
        return '';
    }
    select.disabled = false;
    const options = (moments || []).map((moment) => ({ value: moment, label: 'Momento ' + moment }));
    populateSelect(select, options, String(selected || ''), 'Todos');
    return select.value;
}

/** Competencias de unas métricas de la API: [{ key, label }]. */
export function competencyOptions(metrics) {
    const competencies = (metrics && metrics.competencies) || {};
    return Object.keys(competencies).map((key) => ({ key: key, label: competencies[key].label || key }));
}

/** "Global" (el promedio de las 4) o una competencia. */
export function fillSubjects(select, competencies, selected) {
    const options = [{ value: GLOBAL_SUBJECT, label: 'Global' }]
        .concat(competencies.map((item) => ({ value: item.key, label: item.label })));
    populateSelect(select, options, selected || GLOBAL_SUBJECT, null);
    return select.value;
}

export function subjectLabel(competencies, subject) {
    if (!subject || subject === GLOBAL_SUBJECT) {
        return 'Global';
    }
    const found = competencies.find((item) => item.key === subject);
    return found ? found.label : 'Global';
}

/** Resumen de lo elegido: "Año: 2026 · Periodo: 2026-2 · Momento 2 · Asignatura: Global". */
export function describeFilters(elements, values) {
    const parts = [];
    if (values.year) {
        parts.push('Año: ' + values.year);
    }
    parts.push(values.period ? 'Periodo: ' + values.period : 'Periodo: todo el año');
    parts.push(values.momentText);
    parts.push('Asignatura: ' + values.subjectText);
    elements.context.textContent = parts.filter(Boolean).join(' · ');
}
