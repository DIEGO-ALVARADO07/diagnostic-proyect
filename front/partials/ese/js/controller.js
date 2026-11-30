// Carga de datos y navegación entre las vistas global, programa y estudiante.
//
// `requestNumber` descarta respuestas viejas: si el usuario cambia de vista o
// de filtro antes de que llegue una respuesta, esa respuesta se ignora.

import { apiRequest, errorMessage, makeError } from '../../shared/js/api.js';
import { setText, showState } from '../../shared/js/dom.js';
import { GLOBAL_SUBJECT } from '../../shared/js/filters-panel.js';
import { totalProgramPages } from '../../shared/js/program-cards.js';
import { configureFilters, latestPeriodOf, latestYear, refreshPeriodOptions, updateFilterContext } from './filters.js';
import { buildFilterParams, updateUrl } from './state.js';
import { renderOverview } from './views/overview.js';
import { renderProgram, renderProgramStudents } from './views/program.js';
import { renderStudent } from './views/student.js';

export function createController(ctx) {
    const { root, state, elements } = ctx;

    function showError(error) {
        setText(root, '[data-error-message]', errorMessage(error));
        showState(elements, 'error');
    }

    function renderCurrentData() {
        root.querySelectorAll('[data-level-view]').forEach((view) => {
            view.hidden = view.dataset.levelView !== state.level;
        });
        if (state.level === 'global' && state.overview) {
            renderOverview(ctx, state.overview);
        } else if (state.level === 'program' && state.program) {
            renderProgram(ctx, state.program);
        } else if (state.level === 'student' && state.student) {
            renderStudent(ctx, state.student);
        }
        updateFilterContext(ctx);
    }

    // --- Peticiones -------------------------------------------------------

    function isCurrent(requestNumber) {
        return requestNumber === undefined || requestNumber === state.requestNumber;
    }

    function fetchOverview(requestNumber) {
        return apiRequest(Object.assign({
            resource: 'overview',
            import_id: state.importId,
            page: 1
        }, buildFilterParams(state))).then((overview) => {
            if (isCurrent(requestNumber)) {
                state.overview = overview;
                state.importId = overview.import_id;
                state.filters = overview.filters;
            }
            return overview;
        });
    }

    function fetchProgram(requestNumber) {
        return apiRequest(Object.assign({
            resource: 'program',
            import_id: state.importId,
            program_id: state.programId,
            page: state.page,
            search: state.studentSearch
        }, buildFilterParams(state))).then((program) => {
            if (isCurrent(requestNumber)) {
                state.program = program;
                state.filters = program.filters;
            }
            return program;
        });
    }

    function fetchStudent() {
        if (!state.studentRef) {
            return Promise.reject(makeError('Selecciona de nuevo el estudiante para consultar su historial.', 404));
        }
        return apiRequest({ resource: 'student', ref: state.studentRef }).then((student) => {
            state.student = student;
            return student;
        });
    }

    function requestCurrentData(requestNumber) {
        if (state.level === 'program') {
            return fetchProgram(requestNumber);
        }
        if (state.level === 'student') {
            return fetchStudent();
        }
        return fetchOverview(requestNumber);
    }

    /** Sin import_id: pide la importación activa y luego lo que la vista necesite. */
    function requestFromActiveImport(requestNumber) {
        return apiRequest({ resource: 'active' }).then((result) => {
            state.importId = result.import_id;
            state.filters = result.filters;
            state.overview = result.overview;
            if (!state.year) {
                // Al entrar sin filtros: el periodo más reciente (como el dashboard).
                state.year = latestYear(state.filters);
                state.period = latestPeriodOf(state.filters, state.year);
            }
            if (state.level === 'program') {
                return fetchProgram(requestNumber);
            }
            if (state.level === 'student') {
                if (!state.filters || !state.competencyOptions.length) {
                    return fetchOverview(requestNumber).then((overview) => {
                        configureFilters(ctx, overview);
                        return fetchStudent();
                    });
                }
                return fetchStudent();
            }
            if (state.page > 1 || state.year || state.period || state.moment) {
                return fetchOverview(requestNumber);
            }
            return result.overview;
        });
    }

    // --- Vistas -----------------------------------------------------------

    function loadCurrentView() {
        const requestNumber = ++state.requestNumber;
        showState(elements, 'loading');
        const request = state.importId
            ? requestCurrentData(requestNumber)
            : requestFromActiveImport(requestNumber);

        request.then(() => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            if (!state.year && latestYear(state.filters)) {
                // Llegó sin año (por ejemplo, un enlace viejo): se pide el periodo más reciente.
                state.year = latestYear(state.filters);
                state.period = latestPeriodOf(state.filters, state.year);
                loadCurrentView();
                return;
            }
            showState(elements, 'content');
            renderCurrentData();
            updateUrl(state, true);
        }).catch((error) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            if (state.level === 'global' && !state.importId && error.status === 404) {
                showState(elements, 'empty');
                return;
            }
            showError(error);
        });
    }

    function loadProgramStudents() {
        window.clearTimeout(state.searchTimer);
        const requestNumber = ++state.requestNumber;
        const status = root.querySelector('[data-student-search-status]');
        status.textContent = state.studentSearch ? 'Buscando…' : 'Cargando resultados…';
        fetchProgram(requestNumber).then((program) => {
            if (requestNumber !== state.requestNumber || state.level !== 'program') {
                return;
            }
            renderProgramStudents(ctx, program);
            status.textContent = state.studentSearch ? 'Búsqueda activa' : '';
            updateUrl(state, true);
        }).catch((error) => {
            if (requestNumber !== state.requestNumber || state.level !== 'program') {
                return;
            }
            status.textContent = errorMessage(error);
        });
    }

    // --- Navegación -------------------------------------------------------

    function openProgram(programId) {
        window.clearTimeout(state.searchTimer);
        state.level = 'program';
        state.programId = String(programId);
        state.page = 1;
        state.studentSearch = '';
        state.studentRef = '';
        state.program = null;
        updateUrl(state, false);
        loadCurrentView();
    }

    function openStudent(documentNumber) {
        ++state.requestNumber;
        window.clearTimeout(state.searchTimer);
        showState(elements, 'loading');
        apiRequest({ resource: 'student' }, {
            method: 'POST',
            headers: {
                Accept: 'application/json',
                'Content-Type': 'application/json',
                'X-Dashboard-Request': '1',
                'X-CSRF-Token': root.dataset.csrfToken
            },
            body: JSON.stringify({
                import_id: state.importId,
                document: documentNumber
            })
        }).then((student) => {
            state.student = student;
            state.studentRef = student.student_ref;
            state.level = 'student';
            updateUrl(state, false);
            showState(elements, 'content');
            renderCurrentData();
        }).catch(showError);
    }

    // --- Filtros y paginación ---------------------------------------------

    // Cascada como en el dashboard: cambiar de año elige su periodo más
    // reciente; cambiar de año o de periodo quita el momento.
    function changeYear() {
        state.year = elements.yearFilter.value;
        state.period = latestPeriodOf(state.filters, state.year);
        state.moment = '';
        applyFilters();
    }

    function changePeriod() {
        state.period = elements.periodFilter.value;
        state.moment = '';
        applyFilters();
    }

    function changeMoment() {
        state.moment = elements.momentFilter.value;
        applyFilters();
    }

    function applyFilters() {
        refreshPeriodOptions(ctx);
        state.page = 1;
        updateFilterContext(ctx);
        updateUrl(state, true);
        if (state.level === 'student' && state.student) {
            renderStudent(ctx, state.student);
            return;
        }
        loadCurrentView();
    }

    function changeSubject() {
        state.subject = elements.subjectFilter.value;
        updateFilterContext(ctx);
        updateUrl(state, true);
        renderCurrentData();
    }

    function resetFilters() {
        state.year = latestYear(state.filters);
        state.period = latestPeriodOf(state.filters, state.year);
        state.moment = '';
        state.subject = GLOBAL_SUBJECT;
        state.page = 1;
        state.studentSearch = '';
        elements.yearFilter.value = state.year;
        refreshPeriodOptions(ctx);
        elements.subjectFilter.value = GLOBAL_SUBJECT;
        elements.studentSearch.value = '';
        updateUrl(state, true);
        loadCurrentView();
    }

    function changeGlobalPage(delta) {
        const totalPages = totalProgramPages(state.overview ? state.overview.programs : []);
        const nextPage = state.page + delta;
        if (nextPage < 1 || nextPage > totalPages) {
            return;
        }
        state.page = nextPage;
        updateUrl(state, true);
        renderOverview(ctx, state.overview);
    }

    function changeStudentPage(delta) {
        const totalPages = state.program ? state.program.total_pages : 1;
        const nextPage = state.page + delta;
        if (nextPage < 1 || nextPage > totalPages) {
            return;
        }
        state.page = nextPage;
        updateUrl(state, true);
        loadProgramStudents();
    }

    /** Búsqueda de estudiantes con espera de 300 ms mientras se escribe. */
    function searchStudents(text) {
        state.studentSearch = text;
        state.page = 1;
        ++state.requestNumber;
        window.clearTimeout(state.searchTimer);
        state.searchTimer = window.setTimeout(loadProgramStudents, 300);
    }

    ctx.actions.openProgram = openProgram;
    ctx.actions.openStudent = openStudent;

    return {
        loadCurrentView,
        changeYear,
        changePeriod,
        changeMoment,
        changeSubject,
        resetFilters,
        changeGlobalPage,
        changeStudentPage,
        searchStudents
    };
}
