// Hallazgos bajo las dos mitades, los dos con columnas ESE | CORHUILA: el
// programa más bajo de cada prueba y la competencia más baja en común (con el
// promedio de cada prueba y el de las dos).

import { setText } from '../../shared/js/dom.js';
import { formatNumber, numberOrNull } from '../../shared/js/format.js';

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
    [['ese', 'ESE'], ['corhuila', 'CORHUILA']].forEach(([key, label]) => {
        const side = root.querySelector('[data-lowest-side="' + key + '"]');
        const value = lowest ? numberOrNull(lowest[key + '_average']) : null;
        setText(side, '[data-lowest-name]', lowest ? lowest.label : 'Sin datos para estos filtros');
        setText(side, '[data-lowest-average]', value === null ? '—' : formatNumber(value));
        setText(side, '[data-lowest-common]', !lowest
            ? ''
            : (value === null ? 'Sin datos de ' + label : 'Promedio de las dos: ' + formatNumber(lowest.average)));
    });

    setText(root, '[data-compare-note]', response.note ? 'Nota: ' + response.note : '');
}
