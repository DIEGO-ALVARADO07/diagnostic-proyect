// Sistema → Consumo de servicios (GET /system/usage).
//
// Recuadros con el total del rango, barras de peticiones por hora (o por día
// en 30 y 90 días) con los errores 5xx en rojo, la tabla por servicio con
// "Necesita apoyo", las rutas más lentas y las peticiones por rol. El rango va
// en la URL (&range=7d).

import { apiRequest, errorMessage } from '../../shared/js/api.js';
import { chartElement, chartText, prepareSvg } from '../../shared/js/charts/svg.js';
import { badge, bytes, count, dateTime, duration, element, percent } from './format.js';

const RANGES = ['24h', '7d', '30d', '90d'];
const root = document.querySelector('[data-system-usage]');

/** Barras de peticiones por hora o por día; los errores 5xx en rojo encima. */
function drawTimeline(svg, points, granularity) {
    const width = Math.max(720, points.length * 9);
    const height = 230;
    const left = 46;
    const right = 14;
    const top = 16;
    const bottom = 42;
    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;
    const maximum = Math.max(1, ...points.map((point) => point.requests));
    const slot = plotWidth / points.length;
    const barWidth = Math.max(2, slot * 0.7);
    const hourly = granularity === 'hour';
    prepareSvg(
        svg,
        hourly ? 'Peticiones por hora' : 'Peticiones por día',
        'Barras con las peticiones de cada ' + (hourly ? 'hora' : 'día') + '; en rojo, las que fallaron.',
        '0 0 ' + width + ' ' + height
    );

    for (let tick = 0; tick <= 4; tick += 1) {
        const y = top + plotHeight * tick / 4;
        chartElement(svg, 'line', { x1: left, y1: y, x2: width - right, y2: y, class: 'chart-grid-line' });
        chartText(svg, count(Math.round(maximum * (4 - tick) / 4)), left - 8, y + 4, 'chart-axis-label');
    }

    const labelEvery = Math.ceil(points.length / 12);
    points.forEach((point, index) => {
        const x = left + slot * index + (slot - barWidth) / 2;
        const barHeight = plotHeight * point.requests / maximum;
        const errorHeight = plotHeight * point.server_errors / maximum;
        const start = new Date(point.start);
        const when = hourly
            ? start.toLocaleString('es-CO', { day: 'numeric', month: 'short', hour: 'numeric' })
            : start.toLocaleDateString('es-CO', { day: 'numeric', month: 'short' });
        if (point.requests) {
            const bar = chartElement(svg, 'rect', {
                x: x, y: top + plotHeight - barHeight, width: barWidth, height: barHeight,
                rx: 1.5, class: 'system-bar'
            });
            const title = chartElement(svg, 'title', {}, bar);
            title.textContent = when + ': ' + count(point.requests) + ' peticiones, media '
                + duration(point.avg_ms) + (point.server_errors ? ', ' + count(point.server_errors) + ' con error' : '');
        }
        if (point.server_errors) {
            chartElement(svg, 'rect', {
                x: x, y: top + plotHeight - errorHeight, width: barWidth, height: Math.max(1.5, errorHeight),
                class: 'system-bar-error'
            });
        }
        if (index % labelEvery === 0) {
            chartText(
                svg,
                hourly ? start.toLocaleTimeString('es-CO', { hour: 'numeric' }) : when,
                x + barWidth / 2, height - bottom + 16, 'chart-axis-label system-axis-x'
            );
            if (hourly && (index === 0 || start.getHours() < labelEvery)) {
                chartText(svg, start.toLocaleDateString('es-CO', { day: 'numeric', month: 'short' }),
                    x + barWidth / 2, height - bottom + 30, 'chart-axis-label system-axis-x');
            }
        }
    });
}

function serviceRow(service) {
    const row = element('tr', service.needs_support ? 'system-row-support' : '');
    row.append(
        element('td', 'system-name', service.label),
        element('td', 'system-number', count(service.requests)),
        element('td', 'system-number', percent(service.share)),
        element('td', 'system-number', duration(service.avg_ms)),
        element('td', 'system-number', service.p95_label),
        element('td', 'system-number', duration(service.max_ms)),
        element('td', 'system-number' + (service.server_errors ? ' system-bad' : ''),
            count(service.server_errors) + (service.server_errors ? ' (' + percent(service.server_error_rate) + ')' : '')),
        element('td', 'system-number', count(service.client_errors)),
        element('td', 'system-number', bytes(service.bytes_sent))
    );
    const state = element('td', 'system-state');
    if (service.needs_support) {
        state.appendChild(badge('Necesita apoyo', 'bad'));
        service.reasons.forEach((reason) => state.appendChild(element('small', '', reason)));
    } else {
        state.appendChild(badge('Normal', 'ok'));
    }
    row.appendChild(state);
    return row;
}

if (root) {
    const elements = {
        range: root.querySelector('[data-usage-range]'),
        loading: root.querySelector('[data-usage-loading]'),
        errorBox: root.querySelector('[data-usage-error]'),
        content: root.querySelector('[data-usage-content]')
    };
    const field = (name) => root.querySelector('[data-usage-' + name + ']');
    const params = new URLSearchParams(window.location.search);
    elements.range.value = RANGES.includes(params.get('range')) ? params.get('range') : '24h';

    const show = (state) => {
        elements.loading.hidden = state !== 'loading';
        elements.errorBox.hidden = state !== 'error';
        elements.content.hidden = state !== 'content';
    };

    const render = (data) => {
        const totals = data.totals;
        field('since').textContent = 'Desde ' + dateTime(data.since);
        field('requests').textContent = count(totals.requests);
        field('bytes').textContent = bytes(totals.bytes_sent) + ' enviados';
        field('average').textContent = duration(totals.avg_ms);
        field('errors').textContent = percent(totals.server_error_rate);
        field('errors-note').textContent = count(totals.server_errors) + ' con error 5xx · '
            + count(totals.client_errors) + ' rechazos 4xx';
        field('errors-card').classList.toggle('kpi-card-missing', totals.server_error_rate > data.thresholds.server_error_rate);
        field('slowest').textContent = data.slowest_service || '—';

        const hourly = data.granularity === 'hour';
        field('timeline-title').textContent = hourly ? 'Peticiones por hora' : 'Peticiones por día';
        const peak = data.timeline.reduce((best, point) => (point.requests > (best ? best.requests : 0) ? point : best), null);
        field('peak').textContent = peak ? 'Pico: ' + count(peak.requests) + ' · ' + dateTime(peak.start) : '';
        field('chart-empty').hidden = totals.requests > 0;
        field('chart').toggleAttribute('hidden', totals.requests === 0);
        if (totals.requests) {
            drawTimeline(field('chart'), data.timeline, data.granularity);
        }

        field('services').replaceChildren(...data.services.map(serviceRow));
        field('services-empty').hidden = data.services.length > 0;

        field('routes').replaceChildren(...data.slow_routes.map((route) => {
            const row = element('tr');
            const name = element('td', 'system-route');
            name.append(element('code', '', route.method + ' ' + route.route), element('small', '', route.service));
            row.append(name,
                element('td', 'system-number', count(route.requests)),
                element('td', 'system-number', duration(route.avg_ms)),
                element('td', 'system-number', route.p95_label),
                element('td', 'system-number', duration(route.max_ms)));
            return row;
        }));
        field('roles').replaceChildren(...data.roles.map((role) => {
            const row = element('tr');
            row.append(element('td', 'system-name', role.label),
                element('td', 'system-number', count(role.requests)),
                element('td', 'system-number', percent(role.share)));
            return row;
        }));

        const threshold = data.thresholds;
        field('note').textContent = 'La API mide cada petición y la guarda por hora, cada minuto. '
            + '"p95" es el tiempo bajo el que queda el 95 % de las peticiones. Un servicio necesita apoyo si su p95 pasa de '
            + duration(threshold.slow_p95_ms) + ' o si más del ' + percent(threshold.server_error_rate)
            + ' de sus peticiones falla (5xx). Los rechazos 4xx (datos inválidos, sin permiso) no cuentan como falla. '
            + 'Se conservan 90 días. Actualizado: ' + dateTime(data.generated_at, true);
        show('content');
    };

    const load = () => {
        show('loading');
        apiRequest({ resource: 'system_usage', range: elements.range.value })
            .then(render)
            .catch((error) => {
                field('error-message').textContent = errorMessage(error);
                show('error');
            });
    };

    elements.range.addEventListener('change', () => {
        const url = new URL(window.location.href);
        url.searchParams.set('range', elements.range.value);
        window.history.replaceState(null, '', url);
        load();
    });
    field('refresh').addEventListener('click', load);
    field('retry').addEventListener('click', load);
    load();
}
