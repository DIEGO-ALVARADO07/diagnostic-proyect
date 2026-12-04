// Trazabilidad por estudiante (roles, paso 3b).
//
// Lista (GET /trace/students): todos los estudiantes, de 25 en 25, como una
// tabla de Progreso por programa: una fila por estudiante con su semestre
// actual y M1 → M2 → CORHUILA → M3. Primero los de pruebas más recientes
// (2026-2, 2026-1… hacia atrás). Flechas ‹ › a los lados para pasar de página.
// Filtros: nombre, documento o correo (3 letras o más), programa, año y
// periodo (con año o periodo, los que tienen alguna prueba en él), y prueba
// con su estado (presentó, no presentó o todavía no; la prueba sola no filtra).
// Detalle (GET /trace/students/{id}, ?student=ID): semestre actual, siguiente
// prueba, las 4 etapas y cada evaluación con su momento.
// Para el decano y el director de programa la API ya filtra sus estudiantes.

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import { drawStudentTrend } from '../../shared/js/charts/trend.js';
import { addCell, populateSelect, setText } from '../../shared/js/dom.js';
import { formatNumber, numberOrNull, parsePositiveInteger } from '../../shared/js/format.js';
import { semestersOf, splitPeriod, yearsOf } from '../../shared/js/periods.js';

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

const stageName = (key) => (key === 'CORHUILA' ? 'CORHUILA' : key);

const root = document.querySelector('[data-trace]');

if (root) {
    const elements = {
        query: root.querySelector('[data-trace-query]'),
        program: root.querySelector('[data-trace-program-filter]'),
        year: root.querySelector('[data-trace-year]'),
        semester: root.querySelector('[data-trace-semester]'),
        stage: root.querySelector('[data-trace-stage]'),
        status: root.querySelector('[data-trace-status]'),
        searchPanel: root.querySelector('[data-trace-search-panel]'),
        results: root.querySelector('[data-trace-results]'),
        rows: root.querySelector('[data-trace-rows]'),
        prev: root.querySelector('[data-trace-prev]'),
        next: root.querySelector('[data-trace-next]'),
        loading: root.querySelector('[data-trace-loading]'),
        error: root.querySelector('[data-trace-error]'),
        detail: root.querySelector('[data-trace-detail]')
    };
    const state = {
        studentId: root.dataset.student || '',
        programId: root.dataset.program || '',
        query: root.dataset.search || '',
        page: parsePositiveInteger(root.dataset.page, 1),
        year: root.dataset.year || '',
        period: root.dataset.period || '',
        stage: root.dataset.stage || '',
        status: root.dataset.status || '',
        list: null,
        requestNumber: 0,
        timer: null,
        retry: null
    };
    elements.query.value = state.query;

    /** Prueba y estado: los selects muestran lo del estado y la nota aparece con "No presentó". */
    const syncStageFilters = () => {
        elements.stage.value = state.stage;
        elements.status.value = state.status;
        if (elements.stage.value !== state.stage) {
            state.stage = '';
        }
        if (elements.status.value !== state.status) {
            state.status = '';
        }
        root.querySelector('[data-trace-filter-note]').hidden = state.status !== 'not_presented';
        root.querySelector('[data-trace-stage-hint]').hidden = !(state.stage && !state.status);
    };

    /** list | loading-list | loading | error | detail */
    const show = (name) => {
        const listing = name === 'list' || name === 'loading-list';
        elements.searchPanel.hidden = !listing;
        elements.results.hidden = name !== 'list';
        elements.loading.hidden = name !== 'loading' && name !== 'loading-list';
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
            if (state.period) {
                url.searchParams.set('period', state.period);
            } else if (state.year) {
                url.searchParams.set('year', state.year);
            }
            if (state.stage) {
                url.searchParams.set('stage', state.stage);
            }
            if (state.status) {
                url.searchParams.set('status', state.status);
            }
            if (state.page > 1) {
                url.searchParams.set('page', state.page);
            }
        }
        window.history[push ? 'pushState' : 'replaceState']({}, '', url);
    };

    const fail = (error, retry) => {
        state.retry = retry;
        setText(root, '[data-trace-error-message]', errorMessage(error));
        show('error');
    };

    const setTotal = (text) => {
        const total = root.querySelector('[data-trace-total]');
        total.hidden = !text;
        total.textContent = text || '';
    };

    // --- Lista ---------------------------------------------------------------

    /** Una etapa en la tabla: promedio si la presentó; si no, su estado. */
    const listCell = (stage) => {
        const status = STATUS[stage.status] || { label: stage.status, tone: 'later' };
        const td = element('td', 'trace-cell trace-cell-' + status.tone);
        if (stage.status === 'presented') {
            td.append(element('strong', '', decimal(stage.average)), element('small', '', stage.period || ''));
        } else {
            td.appendChild(element('span', '', status.label));
            if (stage.period) {
                td.appendChild(element('small', '', stage.period));
            }
        }
        td.title = stage.label + ' · semestre ' + stage.semesters + ': ' + status.label;
        return td;
    };

    const renderList = (response) => {
        const head = root.querySelector('[data-trace-list-head]');
        const stages = response.items.length ? response.items[0].stages : [];
        head.replaceChildren(
            element('th', '', 'ESTUDIANTE'),
            element('th', '', 'PROGRAMA'),
            element('th', '', 'SEMESTRE ACTUAL'),
            ...(stages.length ? stages : ['M1', 'M2', 'CORHUILA', 'M3'].map((key) => ({ key: key, semesters: '' })))
                .map((stage) => {
                    const th = element('th', 'programs-stage-head');
                    th.append(element('span', 'programs-stage-name', stageName(stage.key)));
                    if (stage.semesters) {
                        th.appendChild(element('small', '', 'Semestre ' + stage.semesters));
                    }
                    return th;
                })
        );

        elements.rows.replaceChildren();
        response.items.forEach((item) => {
            const row = document.createElement('tr');
            const person = element('td', 'programs-name trace-person');
            const open = element('button', 'programs-open', item.name);
            open.type = 'button';
            open.title = 'Ver sus pruebas una por una';
            open.addEventListener('click', () => openStudent(item.student_id));
            person.append(open, element('small', '', documentText(item)));
            row.appendChild(person);
            addCell(row, item.programs.join(', ') || 'Sin programa');
            addCell(row, item.current_semester
                ? item.current_semester + ' (' + item.current_period + ')'
                : 'Sin matriculados');
            item.stages.forEach((stage) => row.appendChild(listCell(stage)));
            elements.rows.appendChild(row);
        });

        const from = response.total ? (response.page - 1) * response.page_size + 1 : 0;
        const to = Math.min(response.total, response.page * response.page_size);
        setText(root, '[data-trace-page-label]', response.total
            ? 'Página ' + response.page + ' de ' + response.total_pages + ' · ' +
                formatNumber(from) + '–' + formatNumber(to) + ' de ' + formatNumber(response.total)
            : '');
        // Sin resultados: se esconde la tabla vacía y sale un aviso grande. Si
        // buscó a alguien, explica que puede estar solo en matriculados y ofrece
        // buscarlo en Participación con el mismo texto.
        const empty = response.items.length === 0;
        const searched = state.query.length >= MIN_QUERY;
        root.querySelector('[data-trace-pager]').hidden = empty;
        root.querySelector('[data-trace-no-match]').hidden = !empty;
        root.querySelector('[data-trace-no-match-hint]').hidden = !searched;
        setText(root, '[data-trace-no-match-title]', searched
            ? 'No encontramos a «' + state.query + '» en Por estudiante'
            : 'No encontramos estudiantes con esos filtros');
        setText(root, '[data-trace-no-match-text]', searched
            ? 'Revisa que el nombre o el documento estén bien escritos.'
            : 'Prueba con otros filtros o pulsa «Ver todos».');
        const participation = root.querySelector('[data-trace-no-match-participation]');
        if (participation) {
            participation.hidden = !searched;
            participation.href = 'index.php?view=participation&missing_search=' + encodeURIComponent(state.query);
        }
        elements.prev.disabled = response.page <= 1;
        elements.next.disabled = response.page >= response.total_pages;
        setTotal(formatNumber(response.total) + (response.total === 1 ? ' estudiante' : ' estudiantes'));
    };

    const loadList = () => {
        const requestNumber = ++state.requestNumber;
        show('loading-list');
        setText(root, '[data-trace-title]', 'Por estudiante');
        setText(root, '[data-trace-intro]', 'Cada estudiante en las cuatro pruebas de la carrera, hasta el semestre que cursa.');
        const query = state.query.length >= MIN_QUERY ? state.query : '';
        apiRequest({
            resource: 'trace_search', search: query, program_id: state.programId, page: state.page,
            year: state.period ? '' : state.year, period: state.period,
            stage: state.status ? state.stage : '', status: state.status
        }).then((response) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            state.list = response;
            state.page = response.page;
            populateSelect(
                elements.program,
                response.programs.map((program) => ({ value: program.program_id, label: program.name })),
                state.programId,
                'Todos los programas'
            );
            fillPeriodFilters(response.periods || []);
            renderList(response);
            show('list');
            updateUrl(false);
        }).catch((error) => {
            if (requestNumber === state.requestNumber) {
                fail(error, loadList);
            }
        });
    };

    /** Año → Periodo del año, con los periodos que tienen pruebas. */
    const fillPeriodFilters = (periods) => {
        const year = state.period ? splitPeriod(state.period).year : state.year;
        populateSelect(
            elements.year,
            yearsOf(periods).map((item) => ({ value: item, label: item })),
            year,
            'Todos los años'
        );
        populateSelect(
            elements.semester,
            year
                ? semestersOf(periods, year).map((semester) => ({
                    value: year + '-' + semester,
                    label: 'Periodo ' + semester + ' (' + year + '-' + semester + ')'
                }))
                : [],
            state.period,
            'Todo el año'
        );
        elements.semester.disabled = !year;
    };

    const goToPage = (delta) => {
        if (!state.list) {
            return;
        }
        const page = state.page + delta;
        if (page < 1 || page > state.list.total_pages) {
            return;
        }
        state.page = page;
        loadList();
        elements.results.scrollIntoView({ block: 'start', behavior: 'smooth' });
    };

    // --- Detalle ----------------------------------------------------------------

    const renderStages = (stages) => {
        const container = root.querySelector('[data-trace-stages]');
        container.replaceChildren();
        stages.forEach((stage) => {
            const status = STATUS[stage.status] || { label: stage.status, tone: 'later' };
            const card = element('article', 'trace-stage trace-stage-' + status.tone);
            card.append(
                element('span', 'trace-stage-key', stageName(stage.key)),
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
        setTotal(formatNumber(trace.evaluations.length) + (trace.evaluations.length === 1 ? ' prueba' : ' pruebas'));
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
                    label: (evaluation.period || '') + ' · ' + stageName(evaluation.stage),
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

    const load = () => (state.studentId ? loadStudent() : loadList());

    // --- Eventos ---------------------------------------------------------------

    elements.query.addEventListener('input', () => {
        window.clearTimeout(state.timer);
        state.timer = window.setTimeout(() => {
            const query = elements.query.value.trim();
            // Con 1 o 2 letras no se filtra: solo se recarga si cambia lo que se busca.
            const effective = query.length >= MIN_QUERY ? query : '';
            const before = state.query.length >= MIN_QUERY ? state.query : '';
            state.query = query;
            if (effective !== before) {
                state.page = 1;
                loadList();
            }
        }, 300);
    });
    elements.program.addEventListener('change', () => {
        state.programId = elements.program.value;
        state.page = 1;
        loadList();
    });
    elements.year.addEventListener('change', () => {
        state.year = elements.year.value;
        state.period = '';
        state.page = 1;
        loadList();
    });
    elements.semester.addEventListener('change', () => {
        state.period = elements.semester.value;
        state.page = 1;
        loadList();
    });
    elements.stage.addEventListener('change', () => {
        state.stage = elements.stage.value;
        state.page = 1;
        syncStageFilters();
        if (state.status) {
            loadList();
        } else {
            updateUrl(false);
        }
    });
    elements.status.addEventListener('change', () => {
        state.status = elements.status.value;
        state.page = 1;
        syncStageFilters();
        loadList();
    });
    elements.prev.addEventListener('click', () => goToPage(-1));
    elements.next.addEventListener('click', () => goToPage(1));
    root.querySelector('[data-trace-no-match-reset]').addEventListener('click', () => {
        root.querySelector('[data-trace-reset]').click();
    });
    root.querySelector('[data-trace-reset]').addEventListener('click', () => {
        state.query = '';
        state.programId = '';
        state.year = '';
        state.period = '';
        state.stage = '';
        state.status = '';
        state.page = 1;
        elements.query.value = '';
        syncStageFilters();
        loadList();
    });
    root.querySelector('[data-trace-back]').addEventListener('click', () => {
        state.studentId = '';
        updateUrl(true);
        loadList();
    });
    root.querySelector('[data-trace-retry]').addEventListener('click', () => (state.retry || load)());
    window.addEventListener('popstate', () => {
        const params = new URL(window.location.href).searchParams;
        state.studentId = params.get('student') || '';
        state.programId = params.get('program') || '';
        state.query = params.get('search') || '';
        state.page = parsePositiveInteger(params.get('page'), 1);
        state.year = params.get('year') || '';
        state.period = params.get('period') || '';
        state.stage = params.get('stage') || '';
        state.status = params.get('status') || '';
        elements.query.value = state.query;
        syncStageFilters();
        load();
    });

    syncStageFilters();
    load();
}
