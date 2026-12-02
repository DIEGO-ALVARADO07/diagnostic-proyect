// Trazabilidad por estudiante (roles, paso 3b).
//
// Búsqueda (GET /trace/students): por nombre, documento o correo (3 letras o
// más) o por programa (?program=ID, desde Progreso por programa). Detalle
// (GET /trace/students/{id}, ?student=ID): semestre actual, siguiente prueba,
// las etapas M1 → M2 → CORHUILA → M3 y cada evaluación con su momento.
// Para el decano y el director de programa la API ya filtra sus estudiantes.

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import { drawStudentTrend } from '../../shared/js/charts/trend.js';
import { addCell, setText } from '../../shared/js/dom.js';
import { formatNumber, numberOrNull } from '../../shared/js/format.js';

const MIN_QUERY = 3;

const STATUS = {
    presented: { label: 'Presentada', tone: 'ok' },
    not_presented: { label: 'No presentó', tone: 'bad' },
    missing: { label: 'Sin registro', tone: 'bad' },
    current: { label: 'Le toca ahora', tone: 'now' },
    upcoming: { label: 'Más adelante', tone: 'later' }
};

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

const documentText = (item) => item.document
    ? (item.document_type ? item.document_type + ' ' : '') + item.document
    : 'Sin documento';

const root = document.querySelector('[data-trace]');

if (root) {
    const elements = {
        query: root.querySelector('[data-trace-query]'),
        searchPanel: root.querySelector('[data-trace-search-panel]'),
        results: root.querySelector('[data-trace-results]'),
        rows: root.querySelector('[data-trace-rows]'),
        loading: root.querySelector('[data-trace-loading]'),
        error: root.querySelector('[data-trace-error]'),
        detail: root.querySelector('[data-trace-detail]')
    };
    const state = {
        studentId: root.dataset.student || '',
        programId: root.dataset.program || '',
        query: root.dataset.search || '',
        requestNumber: 0,
        timer: null,
        retry: null
    };
    elements.query.value = state.query;

    /** search | results | loading | error | detail */
    const show = (name) => {
        const searching = name === 'search' || name === 'results' || name === 'loading-search';
        elements.searchPanel.hidden = !searching;
        elements.results.hidden = name !== 'results';
        elements.loading.hidden = name !== 'loading' && name !== 'loading-search';
        elements.error.hidden = name !== 'error';
        elements.detail.hidden = name !== 'detail';
    };

    const updateUrl = (push) => {
        const url = new URL('index.php', window.location.href);
        url.searchParams.set('view', 'student_trace');
        if (state.studentId) {
            url.searchParams.set('student', state.studentId);
        } else {
            if (state.programId) {
                url.searchParams.set('program', state.programId);
            }
            if (state.query) {
                url.searchParams.set('search', state.query);
            }
        }
        window.history[push ? 'pushState' : 'replaceState']({}, '', url);
    };

    const fail = (error, retry) => {
        state.retry = retry;
        setText(root, '[data-trace-error-message]', errorMessage(error));
        show('error');
    };

    // --- Búsqueda --------------------------------------------------------------

    const renderResults = (response) => {
        elements.rows.replaceChildren();
        response.items.forEach((item) => {
            const row = document.createElement('tr');
            const person = element('td', 'programs-name');
            const open = element('button', 'programs-open', item.name);
            open.type = 'button';
            open.addEventListener('click', () => openStudent(item.student_id));
            person.appendChild(open);
            row.appendChild(person);
            addCell(row, documentText(item));
            addCell(row, item.programs.join(', ') || 'Sin programa');
            addCell(row, formatNumber(item.tests));
            addCell(row, item.last_test || '—');
            elements.rows.appendChild(row);
        });
        root.querySelector('[data-trace-no-match]').hidden = response.items.length > 0;
        const truncated = root.querySelector('[data-trace-truncated]');
        truncated.hidden = !response.truncated;
        truncated.textContent = 'Se muestran 50 de ' + formatNumber(response.total) + '. Escribe más del nombre o el documento para afinar.';
        const total = root.querySelector('[data-trace-total]');
        total.hidden = false;
        total.textContent = formatNumber(response.total) + (response.total === 1 ? ' estudiante' : ' estudiantes');
    };

    const search = () => {
        const query = elements.query.value.trim();
        state.query = query;
        updateUrl(false);
        if (query.length < MIN_QUERY && !state.programId) {
            root.querySelector('[data-trace-total]').hidden = true;
            show('search');
            return;
        }
        const requestNumber = ++state.requestNumber;
        show('loading-search');
        apiRequest({ resource: 'trace_search', search: query, program_id: state.programId }).then((response) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            renderResults(response);
            show('results');
        }).catch((error) => {
            if (requestNumber === state.requestNumber) {
                fail(error, search);
            }
        });
    };

    const prepareSearch = () => {
        setText(root, '[data-trace-title]', 'Por estudiante');
        setText(root, '[data-trace-intro]', 'Busca a un estudiante para ver cuánto sacó en cada prueba hasta el semestre que cursa.');
        root.querySelector('[data-trace-clear-program]').hidden = !state.programId;
        setText(root, '[data-trace-search-title]', state.programId ? 'Estudiantes del programa' : 'Estudiante');
        setText(root, '[data-trace-hint]', state.programId
            ? 'Todos los estudiantes con alguna prueba en el programa. Escribe para filtrarlos.'
            : 'Escribe al menos 3 letras del nombre, el documento o el correo.');
        search();
    };

    // --- Detalle ----------------------------------------------------------------

    const renderStages = (stages) => {
        const container = root.querySelector('[data-trace-stages]');
        container.replaceChildren();
        stages.forEach((stage) => {
            const status = STATUS[stage.status] || { label: stage.status, tone: 'later' };
            const card = element('article', 'trace-stage trace-stage-' + status.tone);
            card.append(
                element('span', 'trace-stage-key', stage.key === 'CORHUILA' ? 'CORHUILA' : stage.key),
                element('small', '', 'Semestre ' + stage.semesters),
                element('strong', '', decimal(stage.average)),
                element('em', '', stage.period ? status.label + ' · ' + stage.period : status.label)
            );
            container.appendChild(card);
        });
    };

    const renderEvaluations = (trace) => {
        const competencies = trace.evaluations.length ? trace.evaluations[0].competencies : [];
        const head = root.querySelector('[data-trace-head]');
        head.replaceChildren(...['PERIODO', 'PRUEBA', 'SEMESTRE', 'PROGRAMA', 'PROMEDIO', 'NIVEL']
            .concat(competencies.map((item) => item.label.toUpperCase()))
            .map((label) => element('th', '', label)));
        const body = root.querySelector('[data-trace-evaluations]');
        body.replaceChildren();
        trace.evaluations.slice().reverse().forEach((evaluation) => {
            const row = document.createElement('tr');
            addCell(row, evaluation.period || '—');
            addCell(row, evaluation.label, 'programs-name');
            const semester = element('td', '', evaluation.semester ? String(evaluation.semester) : '—');
            if (evaluation.semester_source === 'matriculados') {
                semester.title = 'Del archivo de matriculados de ese periodo.';
                semester.appendChild(element('small', 'programs-tag', 'matriculados'));
            }
            row.appendChild(semester);
            addCell(row, evaluation.program);
            if (!evaluation.presented) {
                const cell = element('td', 'programs-muted', 'No presentó');
                cell.colSpan = 2 + evaluation.competencies.length;
                row.appendChild(cell);
            } else {
                addCell(row, decimal(evaluation.average), 'programs-number');
                addCell(row, decimal(evaluation.level), 'programs-number');
                evaluation.competencies.forEach((competency) => {
                    const cell = element('td', 'programs-number',
                        competency.score === null ? '—' : decimal(competency.score));
                    if (competency.level) {
                        cell.appendChild(element('small', 'trace-level', 'Nivel ' + competency.level));
                    }
                    row.appendChild(cell);
                });
            }
            body.appendChild(row);
        });
    };

    const renderDetail = (trace) => {
        setText(root, '[data-trace-title]', trace.name);
        setText(root, '[data-trace-intro]', trace.emails.join(' · ') || 'Sin correo registrado');
        const total = root.querySelector('[data-trace-total]');
        total.hidden = false;
        total.textContent = formatNumber(trace.evaluations.length) + (trace.evaluations.length === 1 ? ' prueba' : ' pruebas');
        setText(root, '[data-trace-document]', documentText(trace));
        setText(root, '[data-trace-program]', trace.current
            ? trace.current.program
            : (trace.programs.map((program) => program.name).join(', ') || 'Sin programa'));
        setText(root, '[data-trace-semester]', trace.current && trace.current.semester
            ? trace.current.semester + ' (matriculados ' + trace.current.period + ')'
            : 'Sin matriculados');
        setText(root, '[data-trace-next]', trace.next_stage || (trace.current ? 'Ya le tocaron todas' : '—'));
        renderStages(trace.stages);
        drawStudentTrend(
            root.querySelector('[data-trace-chart]'),
            trace.evaluations
                .filter((evaluation) => evaluation.presented)
                .map((evaluation) => ({
                    label: (evaluation.period || '') + ' · ' + (evaluation.stage === 'CORHUILA' ? 'CORHUILA' : evaluation.stage),
                    value: evaluation.average
                })),
            trace.name,
            root.querySelector('[data-trace-chart-empty]')
        );
        renderEvaluations(trace);
    };

    const loadStudent = () => {
        const requestNumber = ++state.requestNumber;
        show('loading');
        apiRequest({ resource: 'trace_student', student_id: state.studentId }).then((trace) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            show('detail');
            renderDetail(trace);
        }).catch((error) => {
            if (requestNumber === state.requestNumber) {
                fail(error, loadStudent);
            }
        });
    };

    function openStudent(studentId) {
        state.studentId = String(studentId);
        updateUrl(true);
        window.scrollTo(0, 0);
        loadStudent();
    }

    const load = () => (state.studentId ? loadStudent() : prepareSearch());

    // --- Eventos ---------------------------------------------------------------

    elements.query.addEventListener('input', () => {
        window.clearTimeout(state.timer);
        state.timer = window.setTimeout(search, 300);
    });
    root.querySelector('[data-trace-back]').addEventListener('click', () => {
        state.studentId = '';
        updateUrl(true);
        prepareSearch();
    });
    root.querySelector('[data-trace-retry]').addEventListener('click', () => (state.retry || load)());
    window.addEventListener('popstate', () => {
        const params = new URL(window.location.href).searchParams;
        state.studentId = params.get('student') || '';
        state.programId = params.get('program') || '';
        state.query = params.get('search') || '';
        elements.query.value = state.query;
        load();
    });

    load();
}
