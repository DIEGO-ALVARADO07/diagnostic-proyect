// Gráfica del detalle de un programa: una línea por etapa (M1, M2, CORHUILA,
// M3) con el promedio del archivo en cada periodo. Un periodo sin dato deja
// un hueco: la línea no inventa valores.

import { chartElement, chartText, prepareSvg } from '../../shared/js/charts/svg.js';
import { formatNumber } from '../../shared/js/format.js';

export function drawProgressChart(svg, emptyElement, legend, periods, stages) {
    const series = stages.map((stage, index) => ({
        stage: stage,
        className: 'program-line program-line-' + index,
        values: periods.map((row) => {
            const cell = row.stages[stage.key];
            return cell && typeof cell.average === 'number' ? cell.average : null;
        })
    })).filter((item) => item.values.some((value) => value !== null));

    legend.replaceChildren();
    if (!series.length) {
        svg.replaceChildren();
        emptyElement.hidden = false;
        return;
    }
    emptyElement.hidden = true;

    const width = Math.max(640, periods.length * 110);
    const height = 260;
    const left = 50;
    const right = 24;
    const top = 20;
    const bottom = 40;
    const plotWidth = width - left - right;
    const plotHeight = height - top - bottom;
    const all = series.flatMap((item) => item.values.filter((value) => value !== null));
    let minimum = Math.min.apply(null, all);
    let maximum = Math.max.apply(null, all);
    if (minimum === maximum) {
        minimum -= 10;
        maximum += 10;
    }
    const padding = (maximum - minimum) * 0.1;
    minimum = Math.max(0, minimum - padding);
    maximum += padding;

    prepareSvg(svg, 'Promedio por periodo y prueba',
        'Una línea por prueba (M1, M2, CORHUILA y M3) con el promedio del archivo en cada periodo.',
        '0 0 ' + width + ' ' + height);

    for (let tick = 0; tick <= 4; tick += 1) {
        const y = top + plotHeight * tick / 4;
        chartElement(svg, 'line', { x1: left, y1: y, x2: width - right, y2: y, class: 'chart-grid-line' });
        chartText(svg, formatNumber(Math.round(maximum - (maximum - minimum) * tick / 4)), left - 22, y + 3, 'chart-axis-label');
    }
    const xOf = (index) => periods.length === 1 ? left + plotWidth / 2 : left + plotWidth * index / (periods.length - 1);
    const yOf = (value) => top + plotHeight * (maximum - value) / (maximum - minimum);
    periods.forEach((row, index) => chartText(svg, row.period, xOf(index), height - 14, 'chart-axis-label'));

    series.forEach((item) => {
        // Tramos continuos: un periodo sin dato corta la línea.
        let segment = [];
        const flush = () => {
            if (segment.length > 1) {
                chartElement(svg, 'polyline', { points: segment.join(' '), class: item.className });
            }
            segment = [];
        };
        item.values.forEach((value, index) => {
            if (value === null) {
                flush();
                return;
            }
            segment.push(xOf(index) + ',' + yOf(value));
            const point = chartElement(svg, 'circle', { cx: xOf(index), cy: yOf(value), r: 4, class: item.className + ' program-point' });
            chartElement(svg, 'title', {}, point).textContent = item.stage.label + ' · ' + periods[index].period + ': ' + formatNumber(value);
        });
        flush();

        const entry = document.createElement('span');
        entry.className = 'program-legend-item';
        const swatch = document.createElement('i');
        swatch.className = item.className;
        entry.append(swatch, document.createTextNode(item.stage.label));
        legend.appendChild(entry);
    });
}
