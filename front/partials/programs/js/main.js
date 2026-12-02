// Programas (roles, paso 2): ESE y CORHUILA de cada programa en un periodo.
//
// Usa GET /compare, el mismo cálculo del Dashboard. Para el decano y el
// director de programa la API ya devuelve solo sus programas y, en
// `scope_programs`, la lista completa de los suyos: así también aparecen los
// que no tienen resultados en el periodo.
//
// Filtros: Año → Periodo → Momento (solo ESE), y búsqueda por nombre (en la
// pantalla, sin volver a consultar).

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import { addCell, populateSelect, setText, showState } from '../../shared/js/dom.js';
import { formatNumber, numberOrNull } from '../../shared/js/format.js';
import { semestersOf, splitPeriod, yearsOf } from '../../shared/js/periods.js';

const WITHOUT_PROGRAM = 'sin-programa';

/** Texto sin tildes ni mayúsculas, para buscar. */
const plain = (text) => String(text || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

const root = document.querySelector('[data-programs]');

if (root) {
    const elements = {
        loading: root.querySelector('[data-programs-loading]'),
        errorBox: root.querySelector('[data-programs-error]'),
        noImport: root.querySelector('[data-programs-empty]'),
        content: root.querySelector('[data-programs-content]'),
        year: root.querySelector('[data-programs-year]'),
        semester: root.querySelector('[data-programs-semester]'),
        moment: root.querySelector('[data-programs-moment]'),
        search: root.querySelector('[data-programs-search]'),
        rows: root.querySelector('[data-programs-rows]'),
        filters: root.querySelector('[data-programs-filters]')
    };
    const state = {
        period: root.dataset.period || '',
        moment: root.dataset.moment || '',
        response: null,
        requestNumber: 0
    };

    const updateUrl = () => {
        const url = new URL('index.php', window.location.href);
        url.searchParams.set('view', 'programs');
        if (state.period) {
            url.searchParams.set('period', state.period);
        }
        if (state.moment) {
            url.searchParams.set('moment', state.moment);
        }
        window.history.replaceState({}, '', url);
    };

    const fillFilters = (response) => {
        const periods = response.filters.periods;
        const current = splitPeriod(response.period);
        populateSelect(elements.year, yearsOf(periods).map((year) => ({ value: year, label: year })), current.year, null);
        populateSelect(
            elements.semester,
            semestersOf(periods, current.year).map((semester) => ({
                value: semester,
                label: 'Periodo ' + semester + ' (' + current.year + '-' + semester + ')'
            })),
            current.semester,
            null
        );
        populateSelect(
            elements.moment,
            response.filters.moments.map((moment) => ({ value: moment, label: 'Momento ' + moment })),
            state.moment,
            'Todos'
        );
    };

    /** Una fila por programa: los del alcance (si lo hay) y los que tienen resultados. */
    const programRows = (response) => {
        const rows = new Map();
        const row = (id, name) => {
            if (!rows.has(id)) {
                rows.set(id, { id: id, name: name, ese: null, corhuila: null });
            }
            return rows.get(id);
        };
        (response.scope_programs || []).forEach((program) => row(program.program_id, program.name));
        ['ese', 'corhuila'].forEach((side) => {
            (response[side] ? response[side].programs : []).forEach((program) => {
                row(program.program_id, program.name)[side] = program.metrics;
            });
        });
        return Array.from(rows.values()).sort((a, b) =>
            (a.id === WITHOUT_PROGRAM) - (b.id === WITHOUT_PROGRAM) || a.name.localeCompare(b.name, 'es'));
    };

    const decimal = (value) => {
        const number = numberOrNull(value);
        return number === null ? '—' : number.toLocaleString('es-CO', { maximumFractionDigits: 1, minimumFractionDigits: 1 });
    };

    /** Promedio, nivel y "presentaron de total" de una prueba; vacío si no hay archivo. */
    const addSideCells = (tableRow, loaded, metrics) => {
        if (!loaded) {
            addCell(tableRow, 'A la espera', 'programs-waiting-cell');
            addCell(tableRow, '');
            addCell(tableRow, '');
            return;
        }
        if (!metrics) {
            addCell(tableRow, 'Sin resultados', 'programs-muted');
            addCell(tableRow, '');
            addCell(tableRow, '');
            return;
        }
        addCell(tableRow, decimal(metrics.average_general), 'programs-number');
        addCell(tableRow, decimal(metrics.average_level), 'programs-number');
        const total = metrics.presentations + metrics.not_presented_records;
        addCell(tableRow, formatNumber(metrics.presentations) + ' de ' + formatNumber(total), 'programs-number');
    };

    const renderRows = () => {
        const response = state.response;
        const query = plain(elements.search.value.trim());
        const rows = programRows(response).filter((item) => plain(item.name).includes(query));
        elements.rows.replaceChildren();
        rows.forEach((item) => {
            const tableRow = document.createElement('tr');
            addCell(tableRow, item.name, 'programs-name');
            addSideCells(tableRow, Boolean(response.ese), item.ese);
            addSideCells(tableRow, Boolean(response.corhuila), item.corhuila);
            elements.rows.appendChild(tableRow);
        });
        root.querySelector('[data-programs-no-match]').hidden = rows.length > 0 || !query;
    };

    const render = (response) => {
        fillFilters(response);
        const scoped = Array.isArray(response.scope_programs);
        const total = programRows(response).filter((item) => item.id !== WITHOUT_PROGRAM).length;
        setText(root, '[data-programs-total]', formatNumber(total) + (total === 1 ? ' programa' : ' programas'));
        setText(root, '[data-programs-intro]', scoped
            ? 'Resultados de ESE y CORHUILA de tus programas en el periodo.'
            : 'Resultados de ESE y CORHUILA de cada programa en el periodo.');
        setText(root, '[data-programs-context]', [
            'Periodo: ' + response.period,
            'ESE: ' + (state.moment ? 'Momento ' + state.moment : 'todos los momentos'),
            'CORHUILA: momento único'
        ].join(' · '));

        const waiting = [];
        if (!response.ese) {
            waiting.push('ESE');
        }
        if (!response.corhuila) {
            waiting.push('CORHUILA');
        }
        const waitingNote = root.querySelector('[data-programs-waiting]');
        waitingNote.hidden = waiting.length === 0;
        waitingNote.textContent = 'A la espera del archivo de ' + waiting.join(' y ') +
            ' de ' + response.period + '. Aparecerá aquí cuando el director de currículo lo cargue.';
        setText(root, '[data-programs-note]', response.note ? 'Nota: ' + response.note : '');
        renderRows();
    };

    /** Sin programas asignados, o sin archivos cargados: un aviso en lugar de la tabla. */
    const showEmpty = (title, message, allowUpload) => {
        setText(root, '[data-programs-empty-title]', title);
        setText(root, '[data-programs-empty-message]', message);
        const upload = root.querySelector('[data-programs-upload]');
        if (upload) {
            upload.hidden = !allowUpload;
        }
        setText(root, '[data-programs-total]', '');
        // Sin periodos no hay nada que filtrar.
        elements.filters.hidden = true;
        showState(elements, 'empty');
    };

    const load = () => {
        const requestNumber = ++state.requestNumber;
        showState(elements, 'loading');
        apiRequest({ resource: 'compare', period: state.period, moment: state.moment }).then((response) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            if (Array.isArray(response.scope_programs) && response.scope_programs.length === 0) {
                showEmpty(
                    'Tu cuenta aún no tiene programas asignados',
                    'Pídele al administrador que vincule tu cuenta a tu facultad o a tus programas.',
                    false
                );
                return;
            }
            if (!response.period) {
                showEmpty(
                    'Aún no hay resultados cargados',
                    'Estamos a la espera de que el director de currículo cargue los archivos de ESE y CORHUILA.',
                    true
                );
                return;
            }
            // Un periodo o momento de la URL que ya no existe se quita.
            if (state.period && !response.filters.periods.includes(state.period)) {
                state.period = '';
                load();
                return;
            }
            if (state.moment && !response.filters.moments.includes(Number(state.moment))) {
                state.moment = '';
                load();
                return;
            }
            state.response = response;
            state.period = response.period;
            elements.filters.hidden = false;
            showState(elements, 'content');
            render(response);
            updateUrl();
        }).catch((error) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            setText(root, '[data-programs-error-message]', errorMessage(error));
            showState(elements, 'error');
        });
    };

    // Cambiar de año elige su periodo más reciente; cambiar de periodo quita el
    // momento, porque cada periodo tiene sus propios momentos.
    elements.year.addEventListener('change', () => {
        const periods = state.response ? state.response.filters.periods : [];
        const semester = semestersOf(periods, elements.year.value)[0];
        state.period = semester ? elements.year.value + '-' + semester : '';
        state.moment = '';
        load();
    });
    elements.semester.addEventListener('change', () => {
        state.period = elements.year.value + '-' + elements.semester.value;
        state.moment = '';
        load();
    });
    elements.moment.addEventListener('change', () => {
        state.moment = elements.moment.value;
        load();
    });
    elements.search.addEventListener('input', () => {
        if (state.response) {
            renderRows();
        }
    });
    root.querySelector('[data-programs-reset]').addEventListener('click', () => {
        state.period = '';
        state.moment = '';
        elements.search.value = '';
        load();
    });
    root.querySelector('[data-programs-retry]').addEventListener('click', load);

    load();
}
