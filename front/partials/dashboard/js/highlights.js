// Hallazgos bajo las dos mitades: el programa más bajo de cada prueba (ESE y
// CORHUILA, lado a lado) y la competencia más baja en común.

import { setText } from '../../shared/js/dom.js';
import { formatNumber, numberOrNull } from '../../shared/js/format.js';

function part(label, value, format) {
    return numberOrNull(value) === null ? label + ': sin datos' : label + ': ' + format(value);
}

const level = (value) => 'N' + formatNumber(value);

/** El más bajo de una prueba; sin datos de esa prueba, lo dice. */
function renderWorstSide(element, worst, loaded) {
    setText(element, '[data-worst-name]', worst
        ? worst.name
        : (loaded ? 'Sin datos para estos filtros' : 'Sin archivo en este periodo'));
    setText(element, '[data-worst-level]', worst ? level(worst.average_level) : '—');
    setText(element, '[data-worst-average]', worst && numberOrNull(worst.average) !== null
        ? 'Promedio: ' + formatNumber(worst.average)
        : '');
}

export function renderHighlights(root, response) {
    renderWorstSide(root.querySelector('[data-worst-side="ese"]'), response.worst_program_ese, Boolean(response.ese));
    renderWorstSide(root.querySelector('[data-worst-side="corhuila"]'), response.worst_program_corhuila, Boolean(response.corhuila));

    const lowest = response.lowest_common_competency;
    setText(root, '[data-lowest-name]', lowest ? lowest.label : 'Sin datos para estos filtros');
    setText(root, '[data-lowest-average]', lowest ? formatNumber(lowest.average) : '—');
    setText(root, '[data-lowest-ese]', lowest ? part('ESE', lowest.ese_average, formatNumber) : '');
    setText(root, '[data-lowest-corhuila]', lowest ? part('CORHUILA', lowest.corhuila_average, formatNumber) : '');

    setText(root, '[data-compare-note]', response.note ? 'Nota: ' + response.note : '');
}
