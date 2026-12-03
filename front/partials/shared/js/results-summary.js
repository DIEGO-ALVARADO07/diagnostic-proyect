// Componente de resumen (plantilla: shared/results-summary.php), común a ESE y CORHUILA.
//
// Recibe las métricas que ya devolvió la API (`kpis` de ESE o `metrics` de
// CORHUILA, con la misma forma) y pinta los 4 indicadores y la gráfica por
// competencia. Con una asignatura elegida, su barra queda resaltada y las
// otras tenues, para que se siga viendo la comparación.

import { drawBars } from './charts/bars.js';
import { setText } from './dom.js';
import { GLOBAL_SUBJECT } from './filters-panel.js';
import { formatNumber, numberOrNull } from './format.js';
import { participation } from './participation.js';

function levelText(value) {
    const level = numberOrNull(value);
    return level === null ? 'Sin datos' : 'N' + formatNumber(level);
}

function generalAverage(metrics) {
    const average = metrics.average_general !== undefined ? metrics.average_general : metrics.average_global;
    return numberOrNull(average);
}

function competencyEntries(metrics) {
    const competencies = metrics.competencies || {};
    return Object.keys(competencies).map((key) => ({
        key: key,
        label: competencies[key].label || key,
        value: numberOrNull(competencies[key].average)
    }));
}

/** La competencia con el promedio más bajo (null si ninguna tiene datos). */
function weakest(entries) {
    return entries.reduce((lowest, entry) => (
        entry.value !== null && (!lowest || entry.value < lowest.value) ? entry : lowest
    ), null);
}

/**
 * @param {HTMLElement} element  La sección [data-summary].
 * @param {{title: string, file: string, metrics: object, subject: string}} data
 */
export function renderResultsSummary(element, data) {
    const metrics = data.metrics || {};
    setText(element, '[data-summary-title]', data.title);
    setText(element, '[data-summary-file]', data.file);
    setText(element, '[data-summary-average]', formatNumber(generalAverage(metrics)));
    setText(element, '[data-summary-level]', levelText(metrics.average_level));
    // Presentaron, habilitados y faltaron (las filas "no presentó" también cuentan).
    const turnout = participation(metrics);
    setText(element, '[data-summary-presented]', turnout.presented);
    setText(element, '[data-summary-enabled]', turnout.presentedNote);
    setText(element, '[data-summary-missing]', turnout.missing);
    setText(element, '[data-summary-missing-note]', turnout.missingNote);

    const entries = competencyEntries(metrics);
    const lowest = weakest(entries);
    setText(element, '[data-summary-weakest]', lowest ? 'Más baja: ' + lowest.label : '');
    drawBars(
        element.querySelector('[data-summary-chart]'),
        entries,
        'Competencias de ' + data.title,
        'Promedio de las 4 competencias comunes en ' + data.title + '.',
        element.querySelector('[data-summary-chart-empty]'),
        { highlightKey: data.subject && data.subject !== GLOBAL_SUBJECT ? data.subject : null }
    );
}
