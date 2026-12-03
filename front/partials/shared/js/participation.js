// Participación en una prueba: cuántos presentaron, cuántos estaban
// habilitados (todas las filas del archivo, presentaran o no) y cuántos
// faltaron por presentar. La usan los recuadros de ESE, CORHUILA y el Dashboard.

import { formatNumber } from './format.js';

/** Textos de los dos recuadros a partir de las métricas de la API. */
export function participation(metrics) {
    const presented = Number(metrics && metrics.presentations) || 0;
    const missing = Number(metrics && metrics.not_presented_records) || 0;
    const enabled = presented + missing;
    const share = (value) => (enabled ? Math.round(value * 100 / enabled) + ' %' : '0 %');
    return {
        presented: formatNumber(presented),
        presentedNote: 'de ' + formatNumber(enabled) + ' habilitados (' + share(presented) + ')',
        missing: formatNumber(missing),
        missingNote: missing ? share(missing) + ' de los habilitados' : 'Todos presentaron'
    };
}
