// Lectura de las métricas que devuelve la API según la asignatura elegida.

import { GLOBAL_SUBJECT } from '../../shared/js/filters-panel.js';
import { numberOrNull } from '../../shared/js/format.js';
import { metricForSubject, metricLabelForSubject } from '../../shared/js/program-cards.js';

export function isGeneralSubject(state) {
    return state.subject === GLOBAL_SUBJECT;
}

export function generalAverage(metrics) {
    if (!metrics) {
        return null;
    }
    let average = metrics.average_general;
    if (average === undefined) {
        average = metrics.average_global;
    }
    return numberOrNull(average);
}

export function competencyEntries(metrics) {
    const competencies = metrics && metrics.competencies ? metrics.competencies : {};
    return Object.keys(competencies).map((key) => ({
        key: key,
        label: competencies[key].label || key,
        value: numberOrNull(competencies[key].average)
    }));
}

export function selectedMetric(state, metrics) {
    return metricForSubject(metrics, state.subject);
}

export function selectedMetricLabel(state) {
    return metricLabelForSubject(state.competencyOptions, state.subject);
}

export function programCompetencyEntries(state, metrics) {
    const competencies = competencyEntries(metrics);
    if (isGeneralSubject(state)) {
        return competencies;
    }
    return competencies.filter((item) => item.key === state.subject);
}
