// Participación por programa (GET /participation): un periodo, todos los
// programas, cuántos debían presentar (matriculados), cuántos presentaron y el
// %, en todas las pruebas o en una (M1, M2, CORHUILA, M3).
//
// Una gráfica de barras (una por programa, de mayor a menor %, con la meta)
// y debajo la tabla con el total institucional. Clic en un programa: su
// Progreso por programa (y desde ahí, sus estudiantes). Una prueba sin
// archivo en el periodo no viene en `stages` de las filas: "A la espera" si
// todavía se puede cargar; si no, "Sin datos". "ESE" suma M1, M2 y M3 (`ese`).
//
// Abajo, quiénes no presentaron (GET /participation/missing): de matriculados,
// con la prueba elegida arriba, un programa y una búsqueda, de 25 en 25.

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import { setText, showState } from '../../shared/js/dom.js';
import { formatNumber, numberOrNull } from '../../shared/js/format.js';

const ALL = 'all';
const ESE = 'ESE';
const ESE_STAGES = ['M1', 'M2', 'M3'];
const SEARCH_DELAY = 350;
const WITHOUT_PROGRAM = 'sin-programa';
const STATUS_LABELS = { cumple: 'Cumple', en_riesgo: 'En riesgo', critico: 'Crítico' };

const percent = (value) => {
    const number = numberOrNull(value);
    return number === null
        ? '—'
        : number.toLocaleString('es-CO', { maximumFractionDigits: 1, minimumFractionDigits: 1 }) + ' %';
};

const count = (value) => (numberOrNull(value) === null ? '—' : formatNumber(value));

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

const statusBadge = (cell) => {
    if (!cell || !cell.status) {
        return element('span', 'participation-status is-none', cell && cell.expected === null ? 'Sin matriculados' : '—');
    }
    return element('span', 'participation-status is-' + cell.status, STATUS_LABELS[cell.status]);
};

/** Explicación de una celda, para el title. */
const cellTitle = (cell) => {
    if (!cell) {
        return 'Sin estudiantes que debieran presentar ni resultados.';
    }
    if (cell.expected === null) {
        return 'Sin matriculados del periodo: ' + formatNumber(cell.presented) + ' presentaron según el archivo.';
    }
    let text = formatNumber(cell.presented) + ' de ' + formatNumber(cell.expected) +
        ' presentaron; faltan ' + formatNumber(cell.missing) + '.';
    if (cell.outside) {
        text += ' Además, ' + formatNumber(cell.outside) + ' presentaron sin estar en el grupo esperado (no entran en el %).';
    }
    return text;
};

const root = document.querySelector('[data-participation]');

if (root) {
    const WAITING_PERIODS = JSON.parse(root.dataset.waitingPeriods || '[]');
    const elements = {
        loading: root.querySelector('[data-participation-loading]'),
        errorBox: root.querySelector('[data-participation-error]'),
        noImport: root.querySelector('[data-participation-empty]'),
        content: root.querySelector('[data-participation-content]'),
        period: root.querySelector('[data-participation-period]'),
        tests: root.querySelector('[data-participation-tests]'),
        bars: root.querySelector('[data-participation-bars]'),
        head: root.querySelector('[data-participation-head]'),
        rows: root.querySelector('[data-participation-rows]'),
        total: root.querySelector('[data-participation-total]'),
        missingProgram: root.querySelector('[data-missing-program]'),
        missingSearch: root.querySelector('[data-missing-search]'),
        missingRows: root.querySelector('[data-missing-rows]')
    };
    const state = {
        period: root.dataset.period || '',
        test: root.dataset.test || ALL,
        response: null,
        requestNumber: 0,
        missingProgram: root.dataset.initialMissingProgram || '',
        missingPage: 1,
        missingRequest: 0,
        // Viene de Por estudiante sin resultados: buscar ahí y bajar a la lista.
        jumpToMissing: Boolean(root.dataset.initialMissingSearch)
    };
    elements.missingSearch.value = root.dataset.initialMissingSearch || '';

    const missingLabel = (period) => (WAITING_PERIODS.includes(period) ? 'A la espera' : 'Sin datos');

    const updateUrl = () => {
        const url = new URL('index.php', window.location.href);
        url.searchParams.set('view', 'participation');
        if (state.period) {
            url.searchParams.set('period', state.period);
        }
        if (state.test !== ALL) {
            url.searchParams.set('test', state.test);
        }
        if (state.missingProgram) {
            url.searchParams.set('missing_program', state.missingProgram);
        }
        window.history.replaceState({}, '', url);
    };

    const loadedStages = () => state.response.stages.filter((stage) => stage.loaded);

    const eseLoaded = () => loadedStages().some((stage) => ESE_STAGES.includes(stage.key));

    /** La celda de la prueba elegida (todas, solo ESE o una). */
    const cellOf = (row) => {
        if (state.test === ALL) {
            return row.total;
        }
        return state.test === ESE ? row.ese : row.stages[state.test];
    };

    /** Los que faltan en cada prueba, sin las que van en 0: [['ESE', 8], ['CORHUILA', 4]]. */
    const missingParts = (row) => {
        const corhuila = row.stages.CORHUILA;
        const parts = [];
        if (eseLoaded() && row.ese.missing) {
            parts.push(['ESE', row.ese.missing]);
        }
        if (corhuila && corhuila.missing) {
            parts.push(['CORHUILA', corhuila.missing]);
        }
        return parts;
    };

    /** "ESE 8 · CORHUILA 4" (texto, para el recuadro y los title). */
    const missingSplit = (row) =>
        missingParts(row).map(([label, value]) => label + ' ' + formatNumber(value)).join(' · ');

    /** Etiquetas pequeñas, una por prueba con faltantes. */
    const missingPills = (row) => {
        const box = element('span', 'participation-split');
        missingParts(row).forEach(([label, value]) => {
            box.appendChild(element('span', 'participation-split-pill is-' + label.toLowerCase(),
                (label === 'CORHUILA' ? 'CORH' : label) + ' ' + formatNumber(value)));
        });
        return box;
    };

    const programUrl = (programId) =>
        'index.php?view=programs&program=' + encodeURIComponent(programId);

    // --- Controles -------------------------------------------------------------

    const renderControls = () => {
        const response = state.response;
        // Solo periodos con matriculados (la API ya los filtra). Con uno solo no
        // hay nada que elegir: se muestra fijo.
        const choosable = response.periods.length > 1;
        root.querySelector('[data-participation-period-field]').hidden = !choosable;
        root.querySelector('[data-participation-period-fixed]').hidden = choosable;
        setText(root, '[data-participation-period-value]', response.period);
        elements.period.replaceChildren();
        response.periods.forEach((period) => {
            const option = element('option', '', period);
            option.value = period;
            option.selected = period === response.period;
            elements.period.appendChild(option);
        });
        elements.tests.replaceChildren();
        const options = [
            { key: ALL, label: 'Todas', loaded: true },
            { key: ESE, label: 'ESE', loaded: eseLoaded(), title: 'Solo ESE: momentos 1, 2 y 3 sumados' }
        ].concat(
            response.stages.map((stage) => ({
                key: stage.key,
                label: stage.key === 'CORHUILA' ? 'CORHUILA' : 'ESE ' + stage.key,
                loaded: stage.loaded,
                title: stage.label + ': semestre ' + stage.semesters
            }))
        );
        options.forEach((option) => {
            const button = element('button', 'participation-test', option.label);
            button.type = 'button';
            button.setAttribute('aria-pressed', String(option.key === state.test));
            if (!option.loaded) {
                button.disabled = true;
                button.classList.add('is-waiting');
                button.title = option.title + '. ' + missingLabel(response.period) + ': no hay archivo en ' + response.period + '.';
                button.appendChild(element('small', '', missingLabel(response.period)));
            } else if (option.title) {
                button.title = option.title + '.';
            }
            button.addEventListener('click', () => {
                state.test = option.key;
                state.missingPage = 1;
                updateUrl();
                render();
                loadMissing();
            });
            elements.tests.appendChild(button);
        });
    };

    // --- Indicadores -------------------------------------------------------

    const renderKpis = () => {
        const cell = cellOf(state.response.totals);
        setText(root, '[data-kpi-expected]', cell ? count(cell.expected) : '—');
        setText(root, '[data-kpi-presented]', cell ? count(cell.presented) : '—');
        setText(root, '[data-kpi-missing]', cell ? count(cell.missing) : '—');
        setText(root, '[data-kpi-missing-note]', state.test === ALL && missingSplit(state.response.totals)
            ? missingSplit(state.response.totals)
            : 'debían y no presentaron');
        setText(root, '[data-kpi-rate]', cell ? percent(cell.rate) : '—');
        setText(root, '[data-kpi-status]', cell && cell.status
            ? STATUS_LABELS[cell.status] + ' (meta ' + formatNumber(state.response.goal) + ' %)'
            : 'meta ' + formatNumber(state.response.goal) + ' %');
        setText(root, '[data-kpi-outside]', cell && cell.outside
            ? '+ ' + formatNumber(cell.outside) + ' fuera del grupo esperado'
            : 'de los que debían presentar');
    };

    // --- Gráfica -----------------------------------------------------------

    const renderBars = () => {
        const response = state.response;
        const rows = response.programs
            .map((row) => ({ row, cell: cellOf(row) }))
            .filter(({ row, cell }) => cell && (cell.expected || cell.presented) && row.program_id !== WITHOUT_PROGRAM);
        // De mayor a menor %; los que no tienen % (sin matriculados) al final.
        rows.sort((a, b) => (numberOrNull(b.cell.rate) ?? -1) - (numberOrNull(a.cell.rate) ?? -1)
            || a.row.name.localeCompare(b.row.name, 'es'));
        elements.bars.replaceChildren();
        if (!rows.length) {
            elements.bars.appendChild(element('p', 'programs-empty-search', 'No hay programas con estudiantes que debieran presentar esta prueba en el periodo.'));
            return;
        }
        elements.bars.style.setProperty('--goal', response.goal + '%');
        elements.bars.style.setProperty('--critical', response.critical + '%');
        rows.forEach(({ row, cell }) => {
            const link = element('a', 'participation-bar-row');
            link.href = programUrl(row.program_id);
            link.title = row.name + ': ' + cellTitle(cell) + ' Clic para ver su progreso.';
            link.appendChild(element('span', 'participation-bar-name', row.name));
            const track = element('span', 'participation-track');
            const fill = element('span', 'participation-fill is-' + (cell.status || 'none'));
            fill.style.width = Math.min(100, numberOrNull(cell.rate) ?? 0) + '%';
            track.append(fill, element('span', 'participation-goal'));
            link.appendChild(track);
            const value = element('span', 'participation-bar-value');
            value.append(
                element('strong', '', percent(cell.rate)),
                element('small', '', cell.expected === null
                    ? formatNumber(cell.presented) + ' presentaron'
                    : formatNumber(cell.presented) + ' de ' + formatNumber(cell.expected))
            );
            link.appendChild(value);
            elements.bars.appendChild(link);
        });
    };

    // --- Tabla -------------------------------------------------------------

    const stageCell = (row, stage) => {
        const td = element('td', 'participation-stage');
        if (!stage.loaded) {
            td.appendChild(element('span', 'programs-waiting-cell', missingLabel(state.response.period)));
            return td;
        }
        const cell = row.stages[stage.key];
        td.title = cellTitle(cell);
        if (!cell || (!cell.expected && !cell.presented)) {
            td.appendChild(element('span', 'programs-muted', '—'));
            return td;
        }
        td.appendChild(element('span', 'participation-stage-value is-' + (cell.status || 'none'),
            cell.rate === null ? formatNumber(cell.presented) : percent(cell.rate)));
        return td;
    };

    const tableRow = (row, isTotal) => {
        const tr = element('tr', isTotal ? 'participation-total-row' : '');
        const cell = cellOf(row);
        const name = element(isTotal ? 'th' : 'td', 'participation-name');
        if (isTotal || row.program_id === WITHOUT_PROGRAM) {
            name.textContent = row.name;
        } else {
            const link = element('a', 'programs-open', row.name);
            link.href = programUrl(row.program_id);
            link.title = 'Ver el progreso de ' + row.name;
            name.appendChild(link);
        }
        tr.appendChild(name);
        tr.appendChild(element('td', 'is-number', cell ? count(cell.expected) : '—'));
        tr.appendChild(element('td', 'is-number', cell ? count(cell.presented) : '—'));
        const missing = element('td', 'is-number participation-missing' + (cell && cell.missing ? ' has-missing' : ''));
        const split = state.test === ALL && cell && cell.missing ? missingSplit(row) : '';
        if (split) {
            // Primero las etiquetas por prueba; el número queda alineado a la derecha.
            missing.appendChild(missingPills(row));
            missing.title = 'Faltan: ' + split.replace(/ (\d)/g, ': $1');
        }
        if (cell && cell.missing && !isTotal) {
            // Clic: la lista de abajo con los de este programa.
            const open = element('button', 'participation-missing-open', count(cell.missing));
            open.type = 'button';
            open.title = 'Ver quiénes faltan en ' + row.name;
            open.addEventListener('click', () => showMissingOf(row.program_id));
            missing.appendChild(open);
        } else {
            missing.appendChild(element('span', 'participation-missing-value', cell ? count(cell.missing) : '—'));
        }
        tr.appendChild(missing);
        const rate = element('td', 'participation-rate');
        if (cell) {
            rate.title = cellTitle(cell);
        }
        const meter = element('span', 'participation-meter');
        const fill = element('span', 'participation-fill is-' + ((cell && cell.status) || 'none'));
        fill.style.width = Math.min(100, (cell && numberOrNull(cell.rate)) ?? 0) + '%';
        meter.appendChild(fill);
        rate.append(meter, element('span', '', cell ? percent(cell.rate) : '—'));
        tr.appendChild(rate);
        const status = element('td');
        status.appendChild(statusBadge(cell));
        tr.appendChild(status);
        state.response.stages.forEach((stage) => tr.appendChild(stageCell(row, stage)));
        return tr;
    };

    const renderTable = () => {
        const response = state.response;
        elements.head.replaceChildren();
        ['Programa', 'Debían presentar', 'Presentaron', 'Faltan', '% participación', 'Estado'].forEach((label, index) => {
            elements.head.appendChild(element('th', index > 0 && index < 4 ? 'is-number' : '', label));
        });
        response.stages.forEach((stage) => {
            const selected = stage.key === state.test || (state.test === ESE && ESE_STAGES.includes(stage.key));
            const th = element('th', 'participation-stage-head' + (selected ? ' is-selected' : ''));
            th.append(
                element('span', '', stage.key),
                element('small', '', 'Sem. ' + stage.semesters)
            );
            th.title = stage.label + ': deben presentarla los de semestre ' + stage.semesters + '.';
            elements.head.appendChild(th);
        });
        // De mayor a menor % en la prueba elegida, como la gráfica; "Sin programa" al final.
        const rows = response.programs.slice().sort((a, b) => {
            if ((a.program_id === WITHOUT_PROGRAM) !== (b.program_id === WITHOUT_PROGRAM)) {
                return a.program_id === WITHOUT_PROGRAM ? 1 : -1;
            }
            const ca = cellOf(a);
            const cb = cellOf(b);
            return ((cb && numberOrNull(cb.rate)) ?? -1) - ((ca && numberOrNull(ca.rate)) ?? -1)
                || a.name.localeCompare(b.name, 'es');
        });
        elements.rows.replaceChildren(...rows.map((row) => tableRow(row, false)));
        elements.total.replaceChildren(tableRow(response.totals, true));
    };

    /** Nombre de la prueba elegida, para títulos. */
    const testTitle = (stage) => {
        if (state.test === ESE) {
            return 'ESE · momentos 1, 2 y 3 · ' + state.response.period;
        }
        return stage
            ? stage.label + ' · semestre ' + stage.semesters + ' · ' + state.response.period
            : 'Todas las pruebas con archivo en ' + state.response.period;
    };

    // --- Quiénes no presentaron ---------------------------------------------

    const missingRow = (student) => {
        const tr = document.createElement('tr');
        const name = element('td', 'participation-student');
        if (student.in_trace) {
            const link = element('a', 'programs-open', student.name);
            link.href = 'index.php?view=student_trace&search=' + encodeURIComponent(student.document);
            link.title = 'Ver sus pruebas en Por estudiante';
            name.appendChild(link);
        } else {
            // Solo está en matriculados: no hay detalle que abrir en Por estudiante.
            name.append(
                element('span', '', student.name),
                element('span', 'participation-no-tests', 'Sin pruebas en el sistema')
            );
            name.title = 'Está en matriculados, pero no aparece en ningún archivo de ESE ni de CORHUILA: '
                + 'o no ha presentado ninguna prueba, o su fila no vino en el archivo cargado. '
                + 'Por eso no sale en Trazabilidad → Por estudiante.';
        }
        tr.appendChild(name);
        tr.appendChild(element('td', 'participation-document', (student.document_type ? student.document_type + ' ' : '') + student.document));
        tr.appendChild(element('td', '', student.program));
        tr.appendChild(element('td', 'is-number', student.semester === null ? '—' : String(student.semester)));
        const tests = element('td');
        student.tests.forEach((key) => {
            tests.appendChild(element('span', 'participation-test-tag', key === 'CORHUILA' ? 'CORHUILA' : 'ESE ' + key));
        });
        tr.appendChild(tests);
        return tr;
    };

    const renderMissing = (response) => {
        const select = elements.missingProgram;
        select.replaceChildren();
        const all = element('option', '', 'Todos los programas');
        all.value = '';
        select.appendChild(all);
        response.programs.forEach((program) => {
            const option = element('option', '', program.name);
            option.value = program.program_id;
            option.selected = program.program_id === state.missingProgram;
            select.appendChild(option);
        });
        if (state.missingProgram && !response.programs.some((program) => program.program_id === state.missingProgram)) {
            // Programa elegido sin nadie que falte en esta prueba: igual se muestra.
            const row = state.response.programs.find((program) => program.program_id === state.missingProgram);
            const option = element('option', '', row ? row.name : 'Programa elegido');
            option.value = state.missingProgram;
            option.selected = true;
            select.appendChild(option);
        }
        setText(root, '[data-missing-eyebrow]', 'NO PRESENTARON · ' + testTitle(
            state.response.stages.find((item) => item.key === state.test)
        ).toUpperCase());
        setText(root, '[data-missing-count]', formatNumber(response.total) + (response.total === 1 ? ' estudiante' : ' estudiantes'));
        const parts = [];
        if (state.test === ALL || state.test === ESE || ESE_STAGES.includes(state.test)) {
            parts.push('ESE: ' + formatNumber(response.ese));
        }
        if (state.test === ALL || state.test === 'CORHUILA') {
            parts.push('CORHUILA: ' + formatNumber(response.corhuila));
        }
        setText(root, '[data-missing-summary]', 'Pruebas sin presentar' +
            (state.missingProgram ? ' en el programa elegido' : '') + ' → ' + parts.join(' · ') +
            '. Un estudiante puede deber más de una.');
        elements.missingRows.replaceChildren(...response.students.map(missingRow));
        const empty = root.querySelector('[data-missing-empty]');
        empty.hidden = response.students.length > 0;
        empty.textContent = elements.missingSearch.value.trim()
            ? 'Ningún estudiante que falte coincide con la búsqueda.'
            : 'Nadie falta: todos los que debían presentar lo hicieron.';
        const pager = root.querySelector('[data-missing-pager]');
        pager.hidden = response.total_pages <= 1;
        setText(root, '[data-missing-page]', 'Página ' + response.page + ' de ' + response.total_pages);
        root.querySelector('[data-missing-prev]').disabled = response.page <= 1;
        root.querySelector('[data-missing-next]').disabled = response.page >= response.total_pages;
        state.missingPage = response.page;
    };

    function loadMissing() {
        if (!state.response) {
            return;
        }
        const requestNumber = ++state.missingRequest;
        const params = {
            resource: 'participation_missing',
            period: state.period,
            test: state.test,
            page: state.missingPage
        };
        if (state.missingProgram) {
            params.program_id = state.missingProgram;
        }
        const search = elements.missingSearch.value.trim();
        if (search) {
            params.search = search;
        }
        apiRequest(params).then((response) => {
            if (requestNumber === state.missingRequest) {
                renderMissing(response);
                if (state.jumpToMissing) {
                    state.jumpToMissing = false;
                    // Después de que el navegador termine de acomodar la página recién cargada.
                    window.setTimeout(() => {
                        root.querySelector('[data-missing-panel]').scrollIntoView({ block: 'start' });
                        elements.missingSearch.focus({ preventScroll: true });
                    }, 150);
                }
            }
        }).catch((error) => {
            if (requestNumber !== state.missingRequest) {
                return;
            }
            elements.missingRows.replaceChildren();
            const empty = root.querySelector('[data-missing-empty]');
            empty.hidden = false;
            empty.textContent = errorMessage(error);
        });
    }

    function showMissingOf(programId) {
        state.missingProgram = programId;
        state.missingPage = 1;
        updateUrl();
        loadMissing();
        root.querySelector('[data-missing-panel]').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    // --- Pantalla ----------------------------------------------------------

    function render() {
        const response = state.response;
        const available = state.test === ALL || (state.test === ESE ? eseLoaded() : loadedStages().some((stage) => stage.key === state.test));
        if (!available) {
            state.test = ALL;
            updateUrl();
        }
        renderControls();
        renderKpis();
        renderBars();
        renderTable();
        const stage = response.stages.find((item) => item.key === state.test);
        setText(root, '[data-participation-chart-eyebrow]', testTitle(stage).toUpperCase());
        const programs = response.programs.filter((row) => row.program_id !== WITHOUT_PROGRAM).length;
        setText(root, '[data-participation-count]', formatNumber(programs) + (programs === 1 ? ' programa' : ' programas'));
        setText(root, '[data-kpi-rate-label]', response.scoped ? 'Participación de tus programas' : 'Participación institucional');
        setText(root, '[data-participation-intro]', response.scoped
            ? 'Tus programas: cuántos estudiantes debían presentar ESE y CORHUILA, cuántos lo hicieron y cuántos faltan.'
            : 'Cuántos estudiantes debían presentar ESE y CORHUILA, cuántos lo hicieron y cuántos faltan.');
        setText(root, '[data-legend-goal]', formatNumber(response.goal));
        setText(root, '[data-legend-critical]', formatNumber(response.critical));
        let info = 'Con matriculados de ' + response.period + ': el % es de los que debían presentar, cuántos lo hicieron. ' +
            'Solo se ofrecen los periodos con archivo de matriculados, porque cambian cada periodo.';
        if (response.unmatched_enrollment) {
            info += ' ' + formatNumber(response.unmatched_enrollment) +
                ' matriculados están en programas que todavía no aparecen en ningún archivo y no se cuentan.';
        }
        setText(root, '[data-participation-info]', info);
        setText(root, '[data-participation-note]', response.note ? 'Nota: ' + response.note : '');
    }

    /** Estado vacío con su título, su mensaje y, si se puede, un botón ('upload', 'enrollment' o 'none'). */
    const showEmptyMessage = (title, message, action) => {
        setText(root, '[data-participation-empty-title]', title);
        setText(root, '[data-participation-empty-message]', message);
        const upload = root.querySelector('[data-participation-upload]');
        if (upload) {
            upload.hidden = action !== 'upload';
        }
        const enrollment = root.querySelector('[data-participation-enrollment]');
        if (enrollment) {
            enrollment.hidden = action !== 'enrollment';
        }
        setText(root, '[data-participation-count]', '');
        showState(elements, 'empty');
    };

    const load = () => {
        const requestNumber = ++state.requestNumber;
        showState(elements, 'loading');
        apiRequest({ resource: 'participation', period: state.period }).then((response) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            if (response.scoped && response.programs.length === 0) {
                // Decano o director de programa sin programas asignados.
                showEmptyMessage(
                    'Tu cuenta aún no tiene programas asignados',
                    'Pídele al administrador que vincule tu cuenta a tu facultad o a tus programas.',
                    'none'
                );
                return;
            }
            if (!response.period) {
                // Con resultados pero sin matriculados no se sabe quién debía presentar.
                if (response.has_results) {
                    showEmptyMessage(
                        'Falta el archivo de matriculados',
                        'La participación se calcula con los matriculados de cada periodo, y ningún periodo con resultados de ESE o CORHUILA los tiene. Cuando se suban, aparecerá aquí.',
                        'enrollment'
                    );
                } else {
                    showEmptyMessage(
                        'Aún no hay resultados cargados',
                        'Estamos a la espera de que el director de currículo cargue los archivos de ESE y CORHUILA.',
                        'upload'
                    );
                }
                return;
            }
            state.response = response;
            state.period = response.period;
            showState(elements, 'content');
            render();
            updateUrl();
            loadMissing();
        }).catch((error) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            setText(root, '[data-participation-error-message]', errorMessage(error));
            showState(elements, 'error');
        });
    };

    elements.period.addEventListener('change', () => {
        state.period = elements.period.value;
        load();
    });
    root.querySelector('[data-participation-retry]').addEventListener('click', load);
    elements.missingProgram.addEventListener('change', () => {
        state.missingProgram = elements.missingProgram.value;
        state.missingPage = 1;
        updateUrl();
        loadMissing();
    });
    let searchTimer = null;
    elements.missingSearch.addEventListener('input', () => {
        window.clearTimeout(searchTimer);
        searchTimer = window.setTimeout(() => {
            state.missingPage = 1;
            loadMissing();
        }, SEARCH_DELAY);
    });
    root.querySelector('[data-missing-prev]').addEventListener('click', () => {
        state.missingPage = Math.max(1, state.missingPage - 1);
        loadMissing();
    });
    root.querySelector('[data-missing-next]').addEventListener('click', () => {
        state.missingPage += 1;
        loadMissing();
    });

    load();
}
