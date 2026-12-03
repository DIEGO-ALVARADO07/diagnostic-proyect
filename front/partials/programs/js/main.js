// Progreso por programa (roles, paso 3a): M1 → M2 → CORHUILA → M3.
//
// Vista general (GET /progress): un periodo, una fila por programa y una
// columna por etapa. Cada celda trae el promedio del archivo, el estricto (los
// que debían presentar según matriculados y no lo hicieron cuentan 0) y
// "presentaron X de Y". Una etapa sin archivo en el periodo no viene en
// `stages`: dice "A la espera" si el periodo todavía se puede cargar (el
// actual o el anterior) y "Sin datos" en los demás. Una con archivo pero sin
// datos del programa viene en null ("Sin resultados").
//
// Detalle (GET /progress/{id}): el programa periodo a periodo, con la gráfica.
// Para el decano y el director de programa la API ya filtra sus programas.

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import { populateSelect, setText, showState } from '../../shared/js/dom.js';
import { formatNumber, numberOrNull } from '../../shared/js/format.js';
import { semestersOf, splitPeriod, yearsOf } from '../../shared/js/periods.js';
import { drawProgressChart } from './chart.js';

const WITHOUT_PROGRAM = 'sin-programa';

/** Texto sin tildes ni mayúsculas, para buscar. */
const plain = (text) => String(text || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

const decimal = (value) => {
    const number = numberOrNull(value);
    return number === null ? '—' : number.toLocaleString('es-CO', { maximumFractionDigits: 1, minimumFractionDigits: 1 });
};

const element = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) {
        node.className = className;
    }
    if (text !== undefined) {
        node.textContent = text;
    }
    return node;
};

/** Encabezado: la primera columna y una por etapa, con su semestre. */
const renderHead = (row, firstLabel, stages) => {
    row.replaceChildren(element('th', '', firstLabel));
    stages.forEach((stage) => {
        const th = element('th', 'programs-stage-head');
        th.append(
            element('span', 'programs-stage-name', stage.key === 'CORHUILA' ? 'CORHUILA' : stage.key),
            element('small', '', 'Semestre ' + stage.semesters)
        );
        th.title = stage.label + ': deben presentarla los de semestre ' + stage.semesters + '.';
        row.appendChild(th);
    });
};

/** Periodos que todavía se pueden cargar (el actual y el anterior). */
const WAITING_PERIODS = JSON.parse((document.querySelector('[data-programs]') || document.body).dataset.waitingPeriods || '[]');

/** Prueba sin archivo: "A la espera" si aún se puede cargar; si no, "Sin datos". */
const missingLabel = (period) => (WAITING_PERIODS.includes(period) ? 'A la espera' : 'Sin datos');

/** Una celda de etapa: promedio, estricto y presentaron de los que debían. */
const stageCell = (cell, loaded, period) => {
    const td = element('td', 'programs-cell');
    if (!loaded) {
        const label = missingLabel(period);
        const span = element('span', 'programs-waiting-cell', label);
        span.title = label === 'A la espera'
            ? 'Todavía no se ha cargado el archivo de esta prueba para ' + period + '.'
            : 'No hay archivo de esta prueba para ' + period + '.';
        td.appendChild(span);
        return td;
    }
    if (!cell) {
        td.appendChild(element('span', 'programs-muted', 'Sin resultados'));
        return td;
    }
    td.appendChild(element('strong', 'programs-average', decimal(cell.average)));
    if (cell.strict_average !== null && cell.strict_average !== undefined) {
        const strict = element('span', 'programs-strict', 'Estricto ' + decimal(cell.strict_average));
        strict.title = 'Los que debían presentar y no lo hicieron cuentan 0.';
        td.appendChild(strict);
    }
    const total = cell.absent === null || cell.absent === undefined
        ? cell.presented + cell.not_presented
        : cell.presented + cell.absent;
    const count = element('small', 'programs-count',
        formatNumber(cell.presented) + ' de ' + formatNumber(total) + ' presentaron');
    count.title = cell.absent === null || cell.absent === undefined
        ? 'Sin matriculados del periodo: el total es el del archivo.'
        : 'Debían presentar ' + formatNumber(cell.expected) + ' según matriculados; ' +
            formatNumber(cell.absent) + ' no presentaron.';
    td.appendChild(count);
    return td;
};

const root = document.querySelector('[data-programs]');

if (root) {
    const elements = {
        loading: root.querySelector('[data-programs-loading]'),
        errorBox: root.querySelector('[data-programs-error]'),
        noImport: root.querySelector('[data-programs-empty]'),
        content: root.querySelector('[data-programs-content]'),
        detail: root.querySelector('[data-program-detail]'),
        filters: root.querySelector('[data-programs-filters]'),
        year: root.querySelector('[data-programs-year]'),
        semester: root.querySelector('[data-programs-semester]'),
        search: root.querySelector('[data-programs-search]'),
        rows: root.querySelector('[data-programs-rows]')
    };
    const state = {
        period: root.dataset.period || '',
        programId: root.dataset.program || '',
        response: null,
        requestNumber: 0
    };

    /** Muestra un estado; el detalle se maneja aparte de showState. */
    const show = (name) => {
        showState(elements, name === 'detail' ? 'none' : name);
        elements.detail.hidden = name !== 'detail';
        elements.filters.hidden = name !== 'content';
    };

    const updateUrl = (push) => {
        const url = new URL('index.php', window.location.href);
        url.searchParams.set('view', 'programs');
        if (state.period) {
            url.searchParams.set('period', state.period);
        }
        if (state.programId) {
            url.searchParams.set('program', state.programId);
        }
        window.history[push ? 'pushState' : 'replaceState']({}, '', url);
    };

    const showEmpty = (title, message, allowUpload) => {
        setText(root, '[data-programs-empty-title]', title);
        setText(root, '[data-programs-empty-message]', message);
        const upload = root.querySelector('[data-programs-upload]');
        if (upload) {
            upload.hidden = !allowUpload;
        }
        setText(root, '[data-programs-total]', '');
        show('empty');
    };

    // --- Vista general -------------------------------------------------------

    const fillFilters = (response) => {
        const current = splitPeriod(response.period);
        populateSelect(elements.year, yearsOf(response.periods).map((year) => ({ value: year, label: year })), current.year, null);
        populateSelect(
            elements.semester,
            semestersOf(response.periods, current.year).map((semester) => ({
                value: semester,
                label: 'Periodo ' + semester + ' (' + current.year + '-' + semester + ')'
            })),
            current.semester,
            null
        );
    };

    const renderRows = () => {
        const response = state.response;
        const loaded = new Set(response.stages.filter((stage) => stage.loaded).map((stage) => stage.key));
        const query = plain(elements.search.value.trim());
        const rows = response.programs.filter((program) => plain(program.name).includes(query));
        elements.rows.replaceChildren();
        rows.forEach((program) => {
            const tr = document.createElement('tr');
            const name = element('td', 'programs-name');
            if (program.program_id === WITHOUT_PROGRAM) {
                name.textContent = program.name;
            } else {
                const open = element('button', 'programs-open', program.name);
                open.type = 'button';
                open.title = 'Ver ' + program.name + ' periodo a periodo';
                open.addEventListener('click', () => openProgram(program.program_id));
                name.appendChild(open);
            }
            tr.appendChild(name);
            response.stages.forEach((stage) => {
                tr.appendChild(stageCell(program.stages[stage.key], loaded.has(stage.key), response.period));
            });
            elements.rows.appendChild(tr);
        });
        root.querySelector('[data-programs-no-match]').hidden = rows.length > 0 || !query;
    };

    const renderOverview = (response) => {
        fillFilters(response);
        renderHead(root.querySelector('[data-programs-head]'), 'PROGRAMA', response.stages);
        const scoped = Array.isArray(response.scope_programs);
        const total = response.programs.filter((program) => program.program_id !== WITHOUT_PROGRAM).length;
        setText(root, '[data-programs-title]', 'Progreso por programa');
        setText(root, '[data-programs-total]', formatNumber(total) + (total === 1 ? ' programa' : ' programas'));
        setText(root, '[data-programs-intro]', scoped
            ? 'Tus programas en las cuatro pruebas de la carrera: M1 → M2 → CORHUILA → M3.'
            : 'Cada programa en las cuatro pruebas de la carrera: M1 → M2 → CORHUILA → M3.');
        const waiting = response.stages.filter((stage) => !stage.loaded).map((stage) => stage.key);
        setText(root, '[data-programs-context]', 'Periodo: ' + response.period +
            (waiting.length ? ' · ' + missingLabel(response.period) + ': ' + waiting.join(', ') : ''));

        let info = response.has_enrollment
            ? 'Con matriculados de ' + response.period + ': se muestra quiénes debían presentar y el promedio estricto.'
            : 'Sin matriculados de ' + response.period + ': solo el promedio del archivo, sin el estricto.';
        if (response.unmatched_enrollment) {
            info += ' ' + formatNumber(response.unmatched_enrollment) +
                ' matriculados están en programas que todavía no aparecen en ningún archivo y no se cuentan.';
        }
        setText(root, '[data-programs-enrollment]', info);
        setText(root, '[data-programs-note]', response.note ? 'Nota: ' + response.note : '');
        renderRows();
    };

    const loadOverview = () => {
        const requestNumber = ++state.requestNumber;
        show('loading');
        apiRequest({ resource: 'progress', period: state.period }).then((response) => {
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
            state.response = response;
            state.period = response.period;
            show('content');
            renderOverview(response);
            updateUrl(false);
        }).catch((error) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            setText(root, '[data-programs-error-message]', errorMessage(error));
            show('error');
        });
    };

    // --- Detalle de un programa -------------------------------------------------

    const renderDetail = (history) => {
        setText(root, '[data-programs-title]', history.program.name);
        root.querySelector('[data-program-students]').href =
            'index.php?view=student_trace&program=' + encodeURIComponent(history.program.program_id);
        setText(root, '[data-programs-intro]', 'Periodo a periodo en M1 → M2 → CORHUILA → M3. El estricto solo aparece en los periodos con matriculados.');
        setText(root, '[data-programs-total]', formatNumber(history.periods.length) + (history.periods.length === 1 ? ' periodo' : ' periodos'));
        drawProgressChart(
            root.querySelector('[data-program-chart]'),
            root.querySelector('[data-program-chart-empty]'),
            root.querySelector('[data-program-legend]'),
            history.periods,
            history.stages
        );
        renderHead(root.querySelector('[data-program-head]'), 'PERIODO', history.stages);
        const body = root.querySelector('[data-program-rows]');
        body.replaceChildren();
        // Del más reciente al más antiguo en la tabla; la gráfica va en orden de tiempo.
        history.periods.slice().reverse().forEach((row) => {
            const tr = document.createElement('tr');
            const period = element('td', 'programs-name', row.period);
            if (row.has_enrollment) {
                period.appendChild(element('small', 'programs-tag', 'con matriculados'));
            }
            tr.appendChild(period);
            history.stages.forEach((stage) => {
                tr.appendChild(stageCell(row.stages[stage.key], row.loaded.includes(stage.key), row.period));
            });
            body.appendChild(tr);
        });
        setText(root, '[data-program-note]', history.note ? 'Nota: ' + history.note : '');
    };

    const loadDetail = () => {
        const requestNumber = ++state.requestNumber;
        show('loading');
        apiRequest({ resource: 'progress_history', program_id: state.programId }).then((history) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            show('detail');
            renderDetail(history);
        }).catch((error) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            setText(root, '[data-programs-error-message]', errorMessage(error));
            show('error');
        });
    };

    const load = () => (state.programId ? loadDetail() : loadOverview());

    function openProgram(programId) {
        state.programId = programId;
        updateUrl(true);
        window.scrollTo(0, 0);
        loadDetail();
    }

    // --- Eventos -------------------------------------------------------------

    // Cambiar de año elige su periodo más reciente.
    elements.year.addEventListener('change', () => {
        const periods = state.response ? state.response.periods : [];
        const semester = semestersOf(periods, elements.year.value)[0];
        state.period = semester ? elements.year.value + '-' + semester : '';
        loadOverview();
    });
    elements.semester.addEventListener('change', () => {
        state.period = elements.year.value + '-' + elements.semester.value;
        loadOverview();
    });
    elements.search.addEventListener('input', () => {
        if (state.response) {
            renderRows();
        }
    });
    root.querySelector('[data-programs-reset]').addEventListener('click', () => {
        state.period = '';
        elements.search.value = '';
        loadOverview();
    });
    root.querySelector('[data-program-back]').addEventListener('click', () => {
        state.programId = '';
        updateUrl(true);
        loadOverview();
    });
    root.querySelector('[data-programs-retry]').addEventListener('click', load);
    // Atrás / adelante del navegador: entrar y salir de un programa.
    window.addEventListener('popstate', () => {
        const params = new URL(window.location.href).searchParams;
        state.programId = params.get('program') || '';
        state.period = params.get('period') || state.period;
        load();
    });

    load();
}
