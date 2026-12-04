// Sistema → Auditoría (GET /audit y /audit/summary).
//
// Arriba, los intentos fallidos seguidos (si los hay) y los recuadros. Luego
// los filtros (fechas, persona, módulo, acción, texto y "solo fallidas") y la
// tabla, de 50 en 50, con "Ver detalle": qué cambió (antes → después), los
// datos de la acción y el navegador completo. Los filtros van en la URL.

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import { badge, count, dateTime, element } from './format.js';

const PAGE_SIZE = 50;
const root = document.querySelector('[data-system-audit]');

const dayStart = (value, plusDays) => {
    if (!value) {
        return '';
    }
    const [year, month, day] = value.split('-').map(Number);
    return new Date(year, month - 1, day + (plusDays || 0)).toISOString();
};

const fullDate = (iso) => new Date(iso).toLocaleString('es-CO', {
    day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit'
});

const timeOnly = (iso) => new Date(iso).toLocaleTimeString('es-CO', { hour: 'numeric', minute: '2-digit' });

function option(value, label) {
    const node = element('option', '', label);
    node.value = value;
    return node;
}

function detailRow(item, columns) {
    const row = element('tr', 'audit-detail');
    const cell = element('td');
    cell.colSpan = columns;
    const grid = element('div', 'audit-detail-grid');

    if (item.changes.length) {
        const box = element('div');
        box.appendChild(element('h4', '', 'Qué cambió'));
        const table = element('table', 'audit-changes');
        const head = element('tr');
        head.append(element('th', '', 'Campo'), element('th', '', 'Antes'), element('th', '', 'Después'));
        table.appendChild(head);
        item.changes.forEach((change) => {
            const line = element('tr');
            line.append(
                element('td', '', change.field),
                element('td', 'audit-before', change.before),
                element('td', 'audit-after', change.after)
            );
            table.appendChild(line);
        });
        box.appendChild(table);
        grid.appendChild(box);
    }

    const facts = item.info.map((fact) => [fact.field, fact.value]);
    if (item.target_id) {
        facts.push(['Id del registro', item.target_id]);
    }
    if (facts.length) {
        const box = element('div');
        box.appendChild(element('h4', '', 'Datos'));
        const table = element('table', 'audit-changes');
        facts.forEach(([field, value]) => {
            const line = element('tr');
            line.append(element('th', '', field), element('td', '', value));
            table.appendChild(line);
        });
        box.appendChild(table);
        grid.appendChild(box);
    }

    const origin = element('div');
    origin.appendChild(element('h4', '', 'Cuándo y desde dónde'));
    origin.appendChild(element('div', '', fullDate(item.occurred_at)));
    origin.appendChild(element('div', '', 'IP: ' + (item.ip || 'sin dato')));
    origin.appendChild(element('div', 'audit-agent', item.user_agent || 'Sin datos del navegador'));
    grid.appendChild(origin);

    cell.appendChild(grid);
    row.appendChild(cell);
    return row;
}

function eventRows(item) {
    const row = element('tr', item.success ? '' : 'audit-row-failed');
    const when = element('td', 'audit-when', dateTime(item.occurred_at, true));

    const who = element('td', 'system-name');
    who.append(document.createTextNode(item.actor_name || 'Sin cuenta'));
    if (item.actor_role_label) {
        who.appendChild(element('small', '', item.actor_role_label));
    }

    const what = element('td');
    what.append(document.createTextNode(item.action_label));
    what.appendChild(element('small', '', item.module_label));

    const target = element('td', 'audit-target', item.target_label || '—');
    const result = element('td');
    result.appendChild(item.success ? badge('Bien', 'ok') : badge('Fallida', 'bad'));
    const motive = item.info.find((fact) => fact.field === 'Motivo');
    if (!item.success && motive) {
        result.appendChild(element('small', '', motive.value));
    }

    const from = element('td', 'audit-from');
    from.append(document.createTextNode(item.ip || '—'));
    if (item.browser) {
        from.appendChild(element('small', '', item.browser));
    }

    const toggleCell = element('td');
    const toggle = element('button', 'audit-toggle', 'Ver detalle');
    toggle.type = 'button';
    toggle.setAttribute('aria-expanded', 'false');
    toggleCell.appendChild(toggle);

    row.append(when, who, what, target, result, from, toggleCell);
    const detail = detailRow(item, 7);
    detail.hidden = true;
    toggle.addEventListener('click', () => {
        detail.hidden = !detail.hidden;
        toggle.textContent = detail.hidden ? 'Ver detalle' : 'Ocultar';
        toggle.setAttribute('aria-expanded', String(!detail.hidden));
    });
    return [row, detail];
}

if (root) {
    const field = (name) => root.querySelector('[data-audit-' + name + ']');
    const inputs = {
        from: field('from'),
        to: field('to'),
        actor: field('actor'),
        module: field('module'),
        action: field('action'),
        text: field('text'),
        failed: field('failed-only')
    };
    const state = { summary: null, page: 1, request: 0 };

    const show = (which) => {
        field('loading').hidden = which !== 'loading';
        field('error').hidden = which !== 'error';
        field('content').hidden = which !== 'content';
    };

    // --- Filtros en la URL ---------------------------------------------------

    const params = new URLSearchParams(window.location.search);
    const fromUrl = {
        from: params.get('from') || '',
        to: params.get('to') || '',
        actor: params.get('actor') || '',
        module: params.get('module') || '',
        action: params.get('action') || '',
        text: params.get('q') || '',
        failed: params.get('failed') === '1'
    };
    state.page = Math.max(1, parseInt(params.get('page'), 10) || 1);

    const saveUrl = () => {
        const url = new URL(window.location.href);
        const values = {
            from: inputs.from.value, to: inputs.to.value, actor: inputs.actor.value,
            module: inputs.module.value, action: inputs.action.value, q: inputs.text.value.trim(),
            failed: inputs.failed.checked ? '1' : '', page: state.page > 1 ? String(state.page) : ''
        };
        Object.entries(values).forEach(([key, value]) => {
            if (value) {
                url.searchParams.set(key, value);
            } else {
                url.searchParams.delete(key);
            }
        });
        window.history.replaceState(null, '', url);
    };

    const fillActions = () => {
        const selected = inputs.action.value || fromUrl.action;
        const modules = state.summary.modules.filter((module) => !inputs.module.value || module.key === inputs.module.value);
        inputs.action.replaceChildren(option('', 'Todas las acciones'));
        modules.forEach((module) => module.actions.forEach((action) => {
            inputs.action.appendChild(option(action.key, (inputs.module.value ? '' : module.label + ': ') + action.label));
        }));
        inputs.action.value = [...inputs.action.options].some((item) => item.value === selected) ? selected : '';
        fromUrl.action = '';
    };

    const fillFilters = (summary) => {
        const actor = inputs.actor.value || fromUrl.actor;
        inputs.actor.replaceChildren(option('', 'Todas las personas'));
        summary.actors.forEach((item) => {
            inputs.actor.appendChild(option(item.id === null ? 'none' : String(item.id), item.name + ' (' + count(item.events) + ')'));
        });
        inputs.actor.value = [...inputs.actor.options].some((item) => item.value === actor) ? actor : '';

        const module = inputs.module.value || fromUrl.module;
        inputs.module.replaceChildren(option('', 'Todos los módulos'));
        summary.modules.forEach((item) => inputs.module.appendChild(option(item.key, item.label)));
        inputs.module.value = summary.modules.some((item) => item.key === module) ? module : '';
        fromUrl.actor = '';
        fromUrl.module = '';
        fillActions();
    };

    // --- Resumen -------------------------------------------------------------

    const renderSummary = (summary) => {
        state.summary = summary;
        field('events').textContent = count(summary.events_24h);
        field('failed').textContent = count(summary.failed_24h);
        field('failed-note').textContent = count(summary.failed_logins_24h) + ' inicios de sesión fallidos en 24 h';
        field('failed-card').classList.toggle('kpi-card-missing', summary.bursts.length > 0);
        field('active').textContent = summary.most_active_7d ? summary.most_active_7d.name : '—';
        field('active-note').textContent = summary.most_active_7d
            ? count(summary.most_active_7d.events) + ' acciones en 7 días'
            : 'Sin acciones en 7 días';
        field('oldest').textContent = summary.oldest_at ? dateTime(summary.oldest_at) : 'Sin registros';
        const years = summary.retention_days / 365;
        field('retention').textContent = 'Se conserva ' + (Number.isInteger(years) ? years + ' años' : summary.retention_days + ' días');
        field('since').textContent = 'Actualizado ' + dateTime(summary.generated_at, true);

        const box = field('bursts');
        box.replaceChildren();
        box.hidden = summary.bursts.length === 0;
        if (summary.bursts.length) {
            box.appendChild(element('strong', '', '! Muchos intentos fallidos seguidos en las últimas 24 horas'));
            const list = element('ul');
            summary.bursts.forEach((burst) => {
                const who = burst.kind === 'ip' ? 'desde la IP ' + burst.value : 'con el usuario «' + burst.value + '»';
                list.appendChild(element('li', '', count(burst.attempts) + ' intentos ' + who + ' entre '
                    + timeOnly(burst.first_at) + ' y ' + timeOnly(burst.last_at) + ' (' + dateTime(burst.first_at).split(',')[0] + ').'));
            });
            box.appendChild(list);
            box.appendChild(element('span', '', 'Solo se avisa: la cuenta no se bloquea. Si no fue la persona, cámbiale la contraseña.'));
        }
        field('note').textContent = 'Se registran los inicios de sesión (también los fallidos), los códigos y cambios de contraseña '
            + 'y todo lo que cambia datos: cuentas, roles, permisos, facultades, importaciones, matriculados y cursos. '
            + 'Las consultas no se registran. Nunca se guardan contraseñas ni códigos. Se resaltan '
            + summary.burst_attempts + ' o más intentos fallidos de un mismo usuario o IP en ' + summary.burst_window_minutes + ' minutos.';
    };

    // --- Lista ---------------------------------------------------------------

    const renderList = (data) => {
        const rows = [];
        data.items.forEach((item) => rows.push(...eventRows(item)));
        field('rows').replaceChildren(...rows);
        field('empty').hidden = data.total > 0;
        field('table').hidden = data.total === 0;
        const first = data.total ? data.offset + 1 : 0;
        const last = data.offset + data.items.length;
        field('total').textContent = data.total
            ? count(first) + '–' + count(last) + ' de ' + count(data.total)
            : '0 acciones';
        const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
        field('pagination').hidden = pages <= 1;
        field('prev').disabled = state.page <= 1;
        field('next').disabled = state.page >= pages;
        field('page').textContent = 'Página ' + state.page + ' de ' + pages;
    };

    const loadList = () => {
        const request = ++state.request;
        field('list-loading').hidden = false;
        saveUrl();
        return apiRequest({
            resource: 'system_audit',
            since: dayStart(inputs.from.value),
            until: dayStart(inputs.to.value, 1),
            actor: inputs.actor.value,
            module: inputs.module.value,
            audit_action: inputs.action.value,
            failed_only: inputs.failed.checked ? '1' : '',
            q: inputs.text.value.trim(),
            offset: String((state.page - 1) * PAGE_SIZE)
        }).then((data) => {
            if (request !== state.request) {
                return;
            }
            const pages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
            if (state.page > pages) {
                state.page = pages;
                loadList();
                return;
            }
            renderList(data);
        }).finally(() => {
            if (request === state.request) {
                field('list-loading').hidden = true;
            }
        });
    };

    const loadAll = () => {
        show(state.summary ? 'content' : 'loading');
        apiRequest({ resource: 'system_audit_summary' })
            .then((summary) => {
                renderSummary(summary);
                fillFilters(summary);
                show('content');
                return loadList();
            })
            .catch((error) => {
                field('error-message').textContent = errorMessage(error);
                state.summary = null;
                show('error');
            });
    };

    const restart = () => {
        state.page = 1;
        loadList().catch((error) => {
            field('error-message').textContent = errorMessage(error);
            show('error');
        });
    };

    inputs.from.value = /^\d{4}-\d{2}-\d{2}$/.test(fromUrl.from) ? fromUrl.from : '';
    inputs.to.value = /^\d{4}-\d{2}-\d{2}$/.test(fromUrl.to) ? fromUrl.to : '';
    inputs.text.value = fromUrl.text;
    inputs.failed.checked = fromUrl.failed;

    [inputs.from, inputs.to, inputs.actor, inputs.action, inputs.failed].forEach((input) => {
        input.addEventListener('change', restart);
    });
    inputs.module.addEventListener('change', () => {
        fillActions();
        restart();
    });
    let typing = null;
    inputs.text.addEventListener('input', () => {
        window.clearTimeout(typing);
        typing = window.setTimeout(restart, 350);
    });
    field('clear').addEventListener('click', () => {
        inputs.from.value = '';
        inputs.to.value = '';
        inputs.actor.value = '';
        inputs.module.value = '';
        fillActions();
        inputs.action.value = '';
        inputs.text.value = '';
        inputs.failed.checked = false;
        restart();
    });
    field('prev').addEventListener('click', () => {
        state.page = Math.max(1, state.page - 1);
        loadList();
    });
    field('next').addEventListener('click', () => {
        state.page += 1;
        loadList();
    });
    field('refresh').addEventListener('click', loadAll);
    field('retry').addEventListener('click', loadAll);
    loadAll();
}
