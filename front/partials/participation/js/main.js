// Participación por programa (GET /participation): un periodo, todos los
// programas, cuántos debían presentar (matriculados), cuántos presentaron y el
// %, en todas las pruebas o en una (M1, M2, CORHUILA, M3).
//
// Una gráfica de barras (una por programa, de mayor a menor %, con la meta)
// y debajo la tabla con el total institucional. Clic en un programa: su
// Progreso por programa (y desde ahí, sus estudiantes). Una prueba sin
// archivo en el periodo no viene en `stages` de las filas: "A la espera" si
// todavía se puede cargar; si no, "Sin datos".

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import { setText, showState } from '../../shared/js/dom.js';
import { formatNumber, numberOrNull } from '../../shared/js/format.js';

const ALL = 'all';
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
        total: root.querySelector('[data-participation-total]')
    };
    const state = {
        period: root.dataset.period || '',
        test: root.dataset.test || ALL,
        response: null,
        requestNumber: 0
    };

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
        window.history.replaceState({}, '', url);
    };

    const loadedStages = () => state.response.stages.filter((stage) => stage.loaded);

    /** La celda de la prueba elegida (o la de todas). */
    const cellOf = (row) => (state.test === ALL ? row.total : row.stages[state.test]);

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
        const options = [{ key: ALL, label: 'Todas', loaded: true }].concat(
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
                updateUrl();
                render();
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
        tr.appendChild(element('td', 'is-number participation-missing' + (cell && cell.missing ? ' has-missing' : ''),
            cell ? count(cell.missing) : '—'));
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
            const th = element('th', 'participation-stage-head' + (stage.key === state.test ? ' is-selected' : ''));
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

    // --- Pantalla ----------------------------------------------------------

    function render() {
        const response = state.response;
        if (state.test !== ALL && !loadedStages().some((stage) => stage.key === state.test)) {
            state.test = ALL;
            updateUrl();
        }
        renderControls();
        renderKpis();
        renderBars();
        renderTable();
        const stage = response.stages.find((item) => item.key === state.test);
        setText(root, '[data-participation-chart-eyebrow]', stage
            ? stage.label.toUpperCase() + ' · SEMESTRE ' + stage.semesters
            : 'TODAS LAS PRUEBAS CON ARCHIVO EN ' + response.period);
        const programs = response.programs.filter((row) => row.program_id !== WITHOUT_PROGRAM).length;
        setText(root, '[data-participation-count]', formatNumber(programs) + (programs === 1 ? ' programa' : ' programas'));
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

    const load = () => {
        const requestNumber = ++state.requestNumber;
        showState(elements, 'loading');
        apiRequest({ resource: 'participation', period: state.period }).then((response) => {
            if (requestNumber !== state.requestNumber) {
                return;
            }
            if (!response.period) {
                // Con resultados pero sin matriculados no se sabe quién debía presentar.
                const needsEnrollment = Boolean(response.has_results);
                setText(root, '[data-participation-empty-title]', needsEnrollment
                    ? 'Falta el archivo de matriculados'
                    : 'Aún no hay resultados cargados');
                setText(root, '[data-participation-empty-message]', needsEnrollment
                    ? 'La participación se calcula con los matriculados de cada periodo, y ningún periodo con resultados de ESE o CORHUILA los tiene. Cuando se suban, aparecerá aquí.'
                    : 'Estamos a la espera de que el director de currículo cargue los archivos de ESE y CORHUILA.');
                const upload = root.querySelector('[data-participation-upload]');
                if (upload) {
                    upload.hidden = needsEnrollment;
                }
                const enrollment = root.querySelector('[data-participation-enrollment]');
                if (enrollment) {
                    enrollment.hidden = !needsEnrollment;
                }
                setText(root, '[data-participation-count]', '');
                showState(elements, 'empty');
                return;
            }
            state.response = response;
            state.period = response.period;
            showState(elements, 'content');
            render();
            updateUrl();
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

    load();
}
