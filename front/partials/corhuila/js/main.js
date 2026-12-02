// Módulo CORHUILA: filtros, resumen con gráfica y programas (los mismos
// componentes que ESE), detalle por programa, tabla de estudiantes y
// asignación manual de programa.
//
// Año y Periodo solo ofrecen los periodos que tienen archivo de CORHUILA
// (corhuila_periods); al entrar se usa el más reciente. CORHUILA tiene un solo
// momento, así que ese filtro queda fijo. La Asignatura no pide datos: cambia
// la barra resaltada y el valor de las tarjetas. Programa (clic en una
// tarjeta), semestre, búsqueda y página van a /excel/dashboard/{import_id}/results.
// Todo queda en la URL, así que atrás / adelante del navegador funcionan.

import { apiPost, apiRequest, errorMessage } from '../../shared/js/api.js';
import { populateSelect, setText, showState } from '../../shared/js/dom.js';
import {
    GLOBAL_SUBJECT,
    competencyOptions,
    describeFilters,
    fillMoments,
    fillPeriods,
    fillSubjects,
    fillYears,
    filterElements,
    latestPeriodOf,
    subjectLabel,
    yearsOfPeriods
} from '../../shared/js/filters-panel.js';
import { formatNumber } from '../../shared/js/format.js';
import {
    bindProgramCardPaging,
    metricForSubject,
    metricLabelForSubject,
    renderProgramCards,
    totalProgramPages
} from '../../shared/js/program-cards.js';
import { renderResultsSummary } from '../../shared/js/results-summary.js';
import { renderResults } from './results.js';
import { renderWithoutProgram } from './without-program.js';
import { can } from '../../shared/js/permissions.js';

const root = document.querySelector('[data-corhuila]');
const SIN_PROGRAMA_ID = 'sin-programa';
const MOMENT_LABEL = 'Momento único (CORHUILA)';

if (root) {
    const filters = filterElements(root);
    const elements = {
        loading: root.querySelector('[data-corhuila-loading]'),
        errorBox: root.querySelector('[data-corhuila-error]'),
        noImport: root.querySelector('[data-corhuila-empty]'),
        content: root.querySelector('[data-corhuila-content]'),
        semester: root.querySelector('[data-corhuila-semester]'),
        search: root.querySelector('[data-corhuila-search]'),
        summary: root.querySelector('[data-summary="corhuila"]'),
        programCards: root.querySelector('[data-program-cards]'),
        programHeading: root.querySelector('[data-program-heading]'),
        resultsStatus: root.querySelector('[data-results-status]'),
        withoutPanel: root.querySelector('[data-without-panel]'),
        status: root.querySelector('[data-without-status]'),
        resolve: root.querySelector('[data-resolve]')
    };
    const positiveInt = (value) => {
        const number = parseInt(value, 10);
        return Number.isInteger(number) && number > 0 ? number : 1;
    };
    const state = {
        period: root.dataset.period || '',
        year: '',
        subject: root.dataset.subject || GLOBAL_SUBJECT,
        programId: root.dataset.programId || '',
        semester: root.dataset.semester || '',
        search: root.dataset.search || '',
        page: positiveInt(root.dataset.page),
        cardsPage: 1,
        csrfToken: root.dataset.csrfToken,
        periods: [],
        competencies: [],
        catalog: null,
        side: null,
        results: null,
        requestNumber: 0,
        resultsRequest: 0,
        searchTimer: null
    };
    elements.search.value = state.search;

    const setStatus = (message, isError) => {
        elements.status.textContent = message;
        elements.status.classList.toggle('is-error', Boolean(isError));
    };

    const pageUrl = () => {
        const url = new URL('index.php', window.location.href);
        url.searchParams.set('view', 'corhuila');
        const values = {
            period: state.period,
            subject: state.subject !== GLOBAL_SUBJECT ? state.subject : '',
            program_id: state.programId,
            semester: state.semester,
            search: state.search,
            page: state.page > 1 ? String(state.page) : ''
        };
        Object.keys(values).forEach((key) => {
            if (values[key]) {
                url.searchParams.set(key, values[key]);
            }
        });
        return url;
    };
    /** `push` = nueva entrada en el historial (entrar o salir de un programa). */
    const updateUrl = (push) => {
        if (push) {
            window.history.pushState({}, '', pageUrl());
        } else {
            window.history.replaceState({}, '', pageUrl());
        }
    };

    const readUrl = () => {
        const params = new URLSearchParams(window.location.search);
        state.period = params.get('period') || '';
        state.subject = params.get('subject') || GLOBAL_SUBJECT;
        state.programId = params.get('program_id') || '';
        state.semester = params.get('semester') || '';
        state.search = params.get('search') || '';
        state.page = positiveInt(params.get('page'));
        elements.search.value = state.search;
    };

    const compare = (period) => apiRequest({ resource: 'compare', period: period });
    const catalog = () => (state.catalog
        ? Promise.resolve(state.catalog)
        : apiRequest({ resource: 'catalog' }).then((result) => {
            state.catalog = result.programs || [];
            return state.catalog;
        }));

    /** Pide /compare del periodo de CORHUILA elegido (o del más reciente si no aplica). */
    const compareForCorhuila = () => compare(state.period).then((response) => {
        const periods = response.filters.corhuila_periods || [];
        if (!periods.length) {
            return { response: response, periods: periods };
        }
        if (!periods.includes(response.period)) {
            state.period = periods[0];
            return compare(state.period).then((again) => ({ response: again, periods: periods }));
        }
        return { response: response, periods: periods };
    });

    const fetchResults = () => apiRequest({
        resource: 'results',
        import_id: state.side.import_id,
        program_id: state.programId,
        semester: state.semester,
        search: state.search,
        page: state.page
    });

    // --- Filtros --------------------------------------------------------------

    /** Año y Periodo con los periodos que tienen archivo; Momento fijo. */
    const renderPeriodFilters = () => {
        state.year = fillYears(filters.year, yearsOfPeriods(state.periods), state.period.slice(0, 4));
        state.period = fillPeriods(filters.period, state.periods, state.year, state.period, null);
        fillMoments(filters.moment, [], '', MOMENT_LABEL);
    };

    /**
     * El semestre (en la tabla de estudiantes) también filtra el resumen y las
     * tarjetas, porque la API calcula las métricas con él; por eso se nombra
     * aquí y en el resumen. La búsqueda solo filtra la tabla.
     */
    const semesterText = () => {
        if (!state.semester || !state.results) {
            return '';
        }
        const option = (state.results.semester_options || []).find((item) => item.value === state.semester);
        return option ? option.label : state.semester;
    };

    const renderFilterContext = () => {
        describeFilters(filters, {
            year: state.year,
            period: state.period,
            momentText: ['Momento único', semesterText()].filter(Boolean).join(' · '),
            subjectText: subjectLabel(state.competencies, state.subject)
        });
    };

    /** El elegido siempre queda en la lista, aunque la búsqueda lo deje en 0. */
    const withSelected = (options, selected, fallbackLabel) => {
        if (selected && !options.some((option) => option.value === selected)) {
            return options.concat([{ value: selected, label: fallbackLabel, count: 0 }]);
        }
        return options;
    };

    const renderSemesters = (results) => {
        const semesters = withSelected(results.semester_options || [], state.semester, state.semester);
        populateSelect(elements.semester, semesters.map((option) => ({
            value: option.value, label: option.label + ' (' + formatNumber(option.count) + ')'
        })), state.semester, 'Todos los semestres');
    };

    // --- Pintar ---------------------------------------------------------------

    const renderSummary = (results) => {
        const inProgram = Boolean(results.program);
        const title = inProgram ? results.program.name : 'CORHUILA';
        elements.programHeading.hidden = !inProgram;
        setText(root, '[data-program-title]', inProgram ? results.program.name : '');
        renderResultsSummary(elements.summary, {
            title: title,
            file: ['Periodo ' + state.period, semesterText(), state.side.filename].filter(Boolean).join(' · '),
            metrics: results.metrics,
            subject: state.subject
        });

        // Dentro de un programa no hay más programas que comparar.
        elements.programCards.hidden = inProgram;
        if (!inProgram) {
            state.cardsPage = renderProgramCards(elements.programCards, results.programs || [], {
                page: state.cardsPage,
                label: metricLabelForSubject(state.competencies, state.subject),
                valueOf: (program) => metricForSubject(program.metrics, state.subject),
                onOpen: (program) => openProgram(program.program_id)
            });
        }
        // "Sin programa" por revisar: en la vista general o en ese mismo programa.
        elements.withoutPanel.hidden = inProgram && state.programId !== SIN_PROGRAMA_ID;
    };

    const renderStudents = (results) => {
        renderResults(root.querySelector('[data-results-rows]'), results.students || []);
        setText(root, '[data-results-total]', formatNumber(results.total_records) + ' filas');
        const scope = results.program
            ? 'Estudiantes de ' + results.program.name + ' en ' + state.period + '.'
            : 'Todos los estudiantes del periodo. Quien está en dos programas aparece una vez por programa.';
        setText(root, '[data-results-copy]', scope + (state.search ? ' Búsqueda: “' + state.search + '”.' : ''));
        root.querySelector('[data-results-empty]').hidden = (results.students || []).length > 0;
        setText(root, '[data-results-page]', 'Página ' + results.page + ' de ' + results.total_pages +
            ' · ' + formatNumber(results.total_records) + ' filas');
        root.querySelector('[data-results-prev]').disabled = results.page <= 1;
        root.querySelector('[data-results-next]').disabled = results.page >= results.total_pages;
        root.querySelector('[data-results-pagination]').hidden = results.total_pages <= 1;
    };

    const render = (results) => {
        state.results = results;
        const competencies = competencyOptions(results.metrics);
        if (competencies.length) {
            state.competencies = competencies;
        }
        state.subject = fillSubjects(filters.subject, state.competencies, state.subject);
        renderFilterContext();
        renderSemesters(results);
        renderSummary(results);
        renderStudents(results);
    };

    // --- Cargar ---------------------------------------------------------------

    /** Un programa que no está en la carga de este periodo vuelve a "Todos". */
    const resultsOrReset = () => fetchResults().catch((error) => {
        if (error.status === 404 && state.programId) {
            state.programId = '';
            state.page = 1;
            return fetchResults();
        }
        throw error;
    });

    const loadWithoutProgram = () => Promise.all([
        apiRequest({ resource: 'without_program', period: state.period }),
        catalog()
    ]).then(([result, programs]) => {
        setText(root, '[data-without-total]', formatNumber(result.total));
        root.querySelector('[data-without-empty]').hidden = result.students.length > 0;
        renderWithoutProgram(
            root.querySelector('[data-without-rows]'), result.students, programs,
            can('manage_corhuila_programs') ? saveProgram : null
        );
    });

    const load = () => {
        const requestNumber = ++state.requestNumber;
        state.resultsRequest += 1;
        window.clearTimeout(state.searchTimer);
        showState(elements, 'loading');
        compareForCorhuila().then(({ response, periods }) => {
            if (requestNumber !== state.requestNumber) {
                return null;
            }
            // Sin archivo en el periodo (no debería pasar: solo se ofrecen los
            // que tienen) se muestra igual que si no hubiera ninguno.
            if (!periods.length || !response.corhuila) {
                showState(elements, 'empty');
                return null;
            }
            state.periods = periods;
            state.period = response.period;
            state.side = response.corhuila;
            renderPeriodFilters();
            return Promise.all([resultsOrReset(), loadWithoutProgram()]).then(([results]) => {
                if (requestNumber !== state.requestNumber) {
                    return;
                }
                render(results);
                updateUrl(false);
                showState(elements, 'content');
            });
        }).catch((error) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            setText(root, '[data-corhuila-error-message]', errorMessage(error));
            showState(elements, 'error');
        });
    };

    /** Cambio de programa, semestre, búsqueda o página: solo vuelve a pedir los resultados. */
    const reloadResults = (push) => {
        if (!state.side) {
            return;
        }
        const requestId = ++state.resultsRequest;
        elements.resultsStatus.textContent = state.search ? 'Buscando…' : 'Cargando resultados…';
        elements.resultsStatus.classList.remove('is-error');
        updateUrl(push);
        resultsOrReset().then((results) => {
            if (requestId !== state.resultsRequest) {
                return;
            }
            render(results);
            elements.resultsStatus.textContent = '';
            updateUrl(false);
        }).catch((error) => {
            if (requestId !== state.resultsRequest) {
                return;
            }
            elements.resultsStatus.textContent = errorMessage(error);
            elements.resultsStatus.classList.add('is-error');
        });
    };

    /** Otro periodo es otra carga: el programa se conserva si existe allí. */
    const changePeriod = (period) => {
        state.period = period;
        state.semester = '';
        state.page = 1;
        state.cardsPage = 1;
        setStatus('');
        load();
    };

    function openProgram(programId) {
        state.programId = String(programId || '');
        state.page = 1;
        reloadResults(true);
        root.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    /** Guarda el programa y vuelve a cargar: el estudiante sale de la lista y los promedios cambian. */
    function saveProgram(student, programId) {
        setStatus('Guardando el programa de ' + student.name + '…');
        return apiPost('assign_program', { student_id: student.student_id, program_id: programId }, state.csrfToken)
            .then((result) => {
                const program = (state.catalog || []).find((item) => Number(item.program_id) === programId);
                setStatus('Se asignó ' + (program ? program.name : 'el programa') + ' a ' + student.name +
                    '. Quedan ' + formatNumber(result.without_program) + ' estudiantes sin programa en total.');
                load();
            })
            .catch((error) => {
                setStatus(errorMessage(error), true);
                throw error;
            });
    }

    // --- Eventos --------------------------------------------------------------

    filters.year.addEventListener('change', () => changePeriod(latestPeriodOf(state.periods, filters.year.value)));
    filters.period.addEventListener('change', () => changePeriod(filters.period.value));
    filters.subject.addEventListener('change', () => {
        state.subject = filters.subject.value;
        updateUrl(false);
        if (state.results) {
            renderFilterContext();
            renderSummary(state.results);
        }
    });
    filters.reset.addEventListener('click', () => {
        state.subject = GLOBAL_SUBJECT;
        state.programId = '';
        state.search = '';
        elements.search.value = '';
        changePeriod(state.periods[0] || '');
    });
    bindProgramCardPaging(elements.programCards, (delta) => {
        const next = state.cardsPage + delta;
        const programs = state.results ? state.results.programs : [];
        if (next >= 1 && next <= totalProgramPages(programs)) {
            state.cardsPage = next;
            renderSummary(state.results);
        }
    });

    elements.semester.addEventListener('change', () => {
        state.semester = elements.semester.value;
        state.page = 1;
        reloadResults(false);
    });
    elements.search.addEventListener('input', () => {
        window.clearTimeout(state.searchTimer);
        state.searchTimer = window.setTimeout(() => {
            state.search = elements.search.value.trim();
            state.page = 1;
            reloadResults(false);
        }, 300);
    });
    root.querySelector('[data-back-all]').addEventListener('click', () => openProgram(''));
    root.querySelector('[data-results-prev]').addEventListener('click', () => {
        if (state.page > 1) {
            state.page -= 1;
            reloadResults(false);
        }
    });
    root.querySelector('[data-results-next]').addEventListener('click', () => {
        if (state.results && state.page < state.results.total_pages) {
            state.page += 1;
            reloadResults(false);
        }
    });

    // Sin permiso para asignar programas no está el botón (screen.php).
    if (elements.resolve) {
        elements.resolve.addEventListener('click', () => {
            elements.resolve.disabled = true;
            setStatus('Recalculando el cruce con matriculados y el histórico de ESE…');
            apiPost('resolve', {}, state.csrfToken).then((result) => {
                setStatus('Cruce recalculado: cambiaron ' + formatNumber(result.changed_rows) +
                    ' filas y quedan ' + formatNumber(result.without_program) + ' estudiantes sin programa en total.');
                load();
            }).catch((error) => {
                setStatus(errorMessage(error), true);
            }).finally(() => {
                elements.resolve.disabled = false;
            });
        });
    }

    root.querySelector('[data-corhuila-retry]').addEventListener('click', load);

    // Atrás / adelante del navegador (entrar y salir de un programa).
    window.addEventListener('popstate', () => {
        const previousPeriod = state.period;
        readUrl();
        if (state.period && state.period === previousPeriod && state.side) {
            reloadResults(false);
        } else {
            load();
        }
    });

    load();
}
