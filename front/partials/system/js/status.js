// Sistema → Estado del sistema (GET /system/status).
//
// Avisos arriba (o "Todo en orden"), recuadros del servidor y la base, y el
// detalle de la API, MySQL, la caché, el correo y el registro de consumo. Se
// actualiza solo cada 30 segundos mientras la pestaña está a la vista.

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import {
    badge, count, dateTime, duration, element, fillFacts, megabytes, percent, uptime
} from './format.js';

const REFRESH_MS = 30000;
const root = document.querySelector('[data-system-status]');

const tone = (value, warn, bad) => (value >= bad ? 'bad' : value >= warn ? 'warn' : 'ok');

if (root) {
    const field = (name) => root.querySelector('[data-status-' + name + ']');
    const elements = { loading: field('loading'), errorBox: field('error'), content: field('content') };
    let loaded = false;
    let timer = null;

    const show = (state) => {
        elements.loading.hidden = state !== 'loading';
        elements.errorBox.hidden = state !== 'error';
        elements.content.hidden = state !== 'content';
    };

    const renderAlerts = (warnings) => {
        const box = field('alerts');
        box.replaceChildren();
        box.className = 'system-alerts ' + (warnings.length ? 'system-alerts-warn' : 'system-alerts-ok');
        if (!warnings.length) {
            box.appendChild(element('strong', '', '✓ Todo en orden'));
            box.appendChild(element('span', '', 'No hay nada que revisar en este momento.'));
            return;
        }
        box.appendChild(element('strong', '', '! Conviene revisar'));
        const list = element('ul');
        warnings.forEach((warning) => list.appendChild(element('li', '', warning)));
        box.appendChild(list);
    };

    const render = (data) => {
        const { api, host, database, cache, mail, metrics } = data;
        field('updated').textContent = 'Actualizado ' + dateTime(data.generated_at, true);
        renderAlerts(data.warnings);

        field('cpu').textContent = percent(host.cpu_percent / 100);
        field('cpu-note').textContent = host.cpu_count + ' núcleos · la API usa ' + percent(api.cpu_percent / 100);
        field('memory').textContent = percent(host.memory_used_percent / 100);
        field('memory-note').textContent = 'de ' + megabytes(host.memory_total_mb) + ' · la API usa ' + megabytes(api.memory_mb);
        field('disk').textContent = host.disk_free_gb.toLocaleString('es-CO') + ' GB';
        field('disk-note').textContent = 'de ' + host.disk_total_gb.toLocaleString('es-CO') + ' GB (' + percent(host.disk_used_percent / 100) + ' usado)';
        field('db').textContent = database.ok ? duration(database.response_ms) : 'Sin respuesta';
        field('db-note').textContent = database.ok ? 'Tiempo de respuesta' : (database.error || 'No responde');

        fillFacts(field('api'), [
            ['Encendida desde', dateTime(api.started_at)],
            ['Tiempo encendida', uptime(api.uptime_seconds)],
            ['Memoria', megabytes(api.memory_mb)],
            ['Procesador', badge(percent(api.cpu_percent / 100), tone(api.cpu_percent, 50, 85))],
            ['Hilos', count(api.threads)],
            ['Proceso (PID)', api.pid],
            ['Python', api.python_version]
        ]);

        const connections = database.connections === null
            ? '—'
            : count(database.connections) + (database.max_connections ? ' de ' + count(database.max_connections) : '');
        fillFacts(field('database'), [
            ['Estado', database.ok ? badge('Responde', 'ok') : badge('No responde', 'bad')],
            ['Motor', database.engine + (database.version ? ' ' + database.version : '')],
            ['Conexiones abiertas', connections],
            ['Conexiones de la API en uso', database.pool_size === null ? '—' : count(database.pool_in_use) + ' de ' + count(database.pool_size)],
            ['Tamaño total', database.size_mb === null ? '—' : megabytes(database.size_mb)]
        ]);
        field('db-size').textContent = database.size_mb === null ? '' : 'Total: ' + megabytes(database.size_mb);
        field('tables').replaceChildren(...database.tables.map((table) => {
            const row = element('tr');
            row.append(element('td', 'system-route', table.name),
                element('td', 'system-number', count(table.rows)),
                element('td', 'system-number', megabytes(table.size_mb)));
            return row;
        }));

        fillFacts(field('cache'), [
            ['Archivos en memoria', count(cache.entries) + ' de ' + count(cache.max_entries)],
            ['Aciertos', count(cache.hits)],
            ['Lecturas de la base', count(cache.misses)],
            ['Tasa de aciertos', cache.hit_rate === null ? 'Sin consultas aún' : percent(cache.hit_rate)]
        ]);

        let mailState = badge('Guarda en archivos', 'warn');
        if (mail.mode === 'smtp') {
            mailState = mail.reachable ? badge('Responde', 'ok') : badge('No responde', 'bad');
        }
        fillFacts(field('mail'), [
            ['Estado', mailState],
            ['Servidor', mail.host ? mail.host + ':' + mail.port : 'Sin configurar (outbox)']
        ]);

        fillFacts(field('metrics'), [
            ['Pendientes en memoria', count(metrics.pending)],
            ['Último guardado', dateTime(metrics.last_flush, true)],
            ['Filas guardadas', count(metrics.stored_rows)],
            ['Datos desde', dateTime(metrics.oldest_hour)],
            ['Se conservan', metrics.retention_days + ' días']
        ]);

        loaded = true;
        show('content');
    };

    const load = () => {
        if (!loaded) {
            show('loading');
        }
        apiRequest({ resource: 'system_status' })
            .then(render)
            .catch((error) => {
                field('error-message').textContent = errorMessage(error);
                loaded = false;
                show('error');
            });
    };

    const schedule = () => {
        window.clearInterval(timer);
        timer = window.setInterval(() => {
            if (!document.hidden) {
                load();
            }
        }, REFRESH_MS);
    };

    field('retry').addEventListener('click', load);
    load();
    schedule();
}
