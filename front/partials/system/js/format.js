// Formatos de Sistema: tiempos, bytes, porcentajes y fechas en hora local.

const integer = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0 });
const oneDecimal = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 1, minimumFractionDigits: 1 });

export const count = (value) => (typeof value === 'number' ? integer.format(value) : '—');

/** 85 ms, 1,2 s. */
export function duration(ms) {
    if (typeof ms !== 'number') {
        return '—';
    }
    return ms >= 1000 ? oneDecimal.format(ms / 1000) + ' s' : integer.format(ms) + ' ms';
}

/** 0,0432 → 4,3 %. */
export function percent(share) {
    return typeof share === 'number' ? oneDecimal.format(share * 100) + ' %' : '—';
}

/** 1536 → 1,5 KB. */
export function bytes(value) {
    if (typeof value !== 'number') {
        return '—';
    }
    const units = ['B', 'KB', 'MB', 'GB'];
    let size = value;
    let unit = 0;
    while (size >= 1024 && unit < units.length - 1) {
        size /= 1024;
        unit += 1;
    }
    return (unit === 0 ? integer.format(size) : oneDecimal.format(size)) + ' ' + units[unit];
}

/** Megabytes de la API (ya vienen en MB) → "512,0 MB" o "1,5 GB". */
export const megabytes = (value) => bytes(typeof value === 'number' ? value * 1024 * 1024 : null);

/** Fecha y hora local: "4 dic., 3:00 p. m.". */
export function dateTime(iso, withSeconds) {
    if (!iso) {
        return '—';
    }
    const options = { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' };
    if (withSeconds) {
        options.second = '2-digit';
    }
    return new Date(iso).toLocaleString('es-CO', options);
}

/** 93784 s → "1 d 2 h 3 min". */
export function uptime(seconds) {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const parts = [];
    if (days) {
        parts.push(days + ' d');
    }
    if (hours || days) {
        parts.push(hours + ' h');
    }
    parts.push(minutes + ' min');
    return parts.join(' ');
}

/** Elemento con clase y texto. */
export function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) {
        node.className = className;
    }
    if (text !== undefined && text !== null) {
        node.textContent = String(text);
    }
    return node;
}

/** Llena una lista <dl> con pares [término, valor]; el valor puede ser un nodo. */
export function fillFacts(list, facts) {
    list.replaceChildren();
    facts.forEach(([term, value]) => {
        const row = element('div', 'system-fact');
        const dd = element('dd');
        if (value instanceof Node) {
            dd.appendChild(value);
        } else {
            dd.textContent = value === null || value === undefined ? '—' : String(value);
        }
        row.append(element('dt', '', term), dd);
        list.appendChild(row);
    });
}

/** Etiqueta de estado: ok (verde), warn (naranja) o bad (rojo). */
export const badge = (text, tone) => element('span', 'system-badge system-badge-' + tone, text);
