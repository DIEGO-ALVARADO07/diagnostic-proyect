// Componente de programas (plantilla: shared/program-cards.php), común a ESE y CORHUILA.
//
// Tarjetas de 6 en 6 con el promedio general o el de la asignatura elegida.
// La página la guarda cada módulo; aquí solo se pinta y se avisa del cambio.

import { drawBubbles } from './charts/bubbles.js';
import { setText } from './dom.js';
import { GLOBAL_SUBJECT, subjectLabel } from './filters-panel.js';
import { formatNumber, numberOrNull } from './format.js';

export const PROGRAMS_PER_PAGE = 6;

/** Valor de la tarjeta: promedio general (Global) o el de la competencia elegida. */
export function metricForSubject(metrics, subject) {
    if (!metrics) {
        return null;
    }
    if (!subject || subject === GLOBAL_SUBJECT) {
        const average = metrics.average_general !== undefined ? metrics.average_general : metrics.average_global;
        return numberOrNull(average);
    }
    const competency = metrics.competencies && metrics.competencies[subject];
    return competency ? numberOrNull(competency.average) : null;
}

/** Texto sobre el valor de la tarjeta: "Promedio general" o el nombre de la competencia. */
export function metricLabelForSubject(competencies, subject) {
    return !subject || subject === GLOBAL_SUBJECT ? 'Promedio general' : subjectLabel(competencies, subject);
}

export function totalProgramPages(programs) {
    return Math.max(1, Math.ceil((programs || []).length / PROGRAMS_PER_PAGE));
}

/**
 * Pinta la página `page` (se ajusta si ya no existe) y devuelve la página pintada.
 *
 * @param {HTMLElement} element  La sección [data-program-cards].
 * @param {Array} programs       Programas con { program_id, name, metrics }.
 * @param {{page: number, label: string, valueOf: Function, onOpen: Function}} options
 */
export function renderProgramCards(element, programs, options) {
    const list = programs || [];
    const totalPages = totalProgramPages(list);
    const page = Math.min(Math.max(1, options.page || 1), totalPages);
    const start = (page - 1) * PROGRAMS_PER_PAGE;
    drawBubbles(
        element.querySelector('[data-program-bubbles]'),
        element.querySelector('[data-empty-bubbles]'),
        list.slice(start, start + PROGRAMS_PER_PAGE),
        { label: options.label, valueOf: options.valueOf, onOpen: options.onOpen }
    );
    const total = formatNumber(list.length) + (list.length === 1 ? ' programa' : ' programas');
    setText(element, '[data-program-page-label]', total);
    setText(element, '[data-program-pages]', 'Página ' + page + ' de ' + totalPages + ' · ' + total);
    element.querySelector('[data-program-prev]').disabled = page <= 1;
    element.querySelector('[data-program-next]').disabled = page >= totalPages;
    element.querySelector('[data-program-pagination]').hidden = totalPages <= 1;
    return page;
}

/** Conecta Anterior / Siguiente: `onPage(-1)` o `onPage(1)`. */
export function bindProgramCardPaging(element, onPage) {
    element.querySelector('[data-program-prev]').addEventListener('click', () => onPage(-1));
    element.querySelector('[data-program-next]').addEventListener('click', () => onPage(1));
}
