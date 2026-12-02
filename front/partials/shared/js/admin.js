// Ayudas de las pantallas de Seguridad (Usuarios, Crear cuenta, Roles,
// Permisos y Facultades): llamadas al proxy partials/shared/admin.php,
// ventanas con formulario, pestañas y listas de casillas.

const ENDPOINT = 'partials/shared/admin.php';

function failure(message, status, data) {
    const error = new Error(message);
    error.status = status;
    error.data = data;
    return error;
}

/** Texto para mostrar de un error de la API (o del proxy). */
export function adminError(error) {
    const detail = error && error.data ? error.data.detail : null;
    if (typeof detail === 'string') {
        return detail;
    }
    if (Array.isArray(detail) && detail.length && detail[0].msg) {
        // Validación de FastAPI (422): el primer campo que falló.
        return 'Revisa los datos: ' + detail[0].msg;
    }
    if (error && error.status === 403) {
        return 'Solo el superadmin puede hacer esto.';
    }
    return (error && error.message) || 'Verifica que la API esté disponible e inténtalo nuevamente.';
}

function send(url, options) {
    return fetch(url.toString(), options).then((response) => response.json().catch(() => {
        throw failure('La aplicación recibió una respuesta no válida.', response.status);
    }).then((data) => {
        if (response.status === 401) {
            window.location.assign('login.php');
            throw failure('La sesión expiró.', 401, data);
        }
        if (!response.ok) {
            throw failure(adminError({ status: response.status, data: data }), response.status, data);
        }
        return data;
    }));
}

/** Consulta una lista: users, roles_inactive, faculties, programs, etc. */
export function adminList(resource) {
    const url = new URL(ENDPOINT, window.location.href);
    url.searchParams.set('resource', resource);
    return send(url, { headers: { Accept: 'application/json' } });
}

/** Crea, edita, desactiva, reactiva o elimina para siempre un registro. */
export function adminChange(csrfToken, entity, action, id, data) {
    const url = new URL(ENDPOINT, window.location.href);
    url.searchParams.set('resource', 'change');
    return send(url, {
        method: 'POST',
        headers: {
            Accept: 'application/json',
            'Content-Type': 'application/json',
            'X-CSRF-Token': csrfToken
        },
        body: JSON.stringify({ entity: entity, action: action, id: id, data: data || {} })
    });
}

/** Texto en minúsculas y sin tildes, para buscar ("Ingeniería" = "ingenieria"). */
export function plain(text) {
    return String(text || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLocaleLowerCase();
}

/** Crea un elemento: el('button', {class: 'x', type: 'button'}, 'Texto'). */
export function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([key, value]) => {
        if (value === null || value === undefined || value === false) {
            return;
        }
        if (key === 'class') {
            node.className = value;
        } else if (key.startsWith('on') && typeof value === 'function') {
            node.addEventListener(key.slice(2), value);
        } else if (value === true) {
            node.setAttribute(key, '');
        } else {
            node.setAttribute(key, String(value));
        }
    });
    children.flat().forEach((child) => {
        if (child !== null && child !== undefined && child !== false) {
            node.append(child instanceof Node ? child : String(child));
        }
    });
    return node;
}

/** Fecha y hora local. La API guarda UTC sin zona. */
export function formatDate(value) {
    if (!value) {
        return '—';
    }
    const date = new Date(value.endsWith('Z') ? value : value + 'Z');
    if (Number.isNaN(date.getTime())) {
        return value;
    }
    return date.toLocaleString('es-CO', { dateStyle: 'medium', timeStyle: 'short' });
}

export function setStatus(element, message, isError) {
    element.textContent = message || '';
    element.classList.toggle('is-error', Boolean(isError));
}

/** Pestañas: botones [data-tab="x"] muestran el panel [data-panel="x"]. */
export function setupTabs(root, onChange) {
    const buttons = Array.from(root.querySelectorAll('[data-tab]'));
    const panels = Array.from(root.querySelectorAll('[data-panel]'));
    const select = (name) => {
        buttons.forEach((button) => {
            const active = button.dataset.tab === name;
            button.classList.toggle('is-active', active);
            button.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        panels.forEach((panel) => {
            panel.hidden = panel.dataset.panel !== name;
        });
        if (onChange) {
            onChange(name);
        }
    };
    buttons.forEach((button) => button.addEventListener('click', () => select(button.dataset.tab)));
    return select;
}

/**
 * Lista de casillas con buscador opcional.
 * options: [{value, label, hint?, disabled?, group?}]; checked: valores marcados.
 * Devuelve {node, values()} con los valores (números) marcados.
 */
export function checklist(options, checked, settings) {
    const config = settings || {};
    const selected = new Set((checked || []).map(Number));
    const list = el('div', { class: 'checklist' + (config.columns ? ' is-columns' : '') });
    let lastGroup = null;
    options.forEach((option) => {
        if (option.group && option.group !== lastGroup) {
            lastGroup = option.group;
            list.append(el('p', { class: 'checklist-group' }, option.group));
        }
        const input = el('input', {
            type: 'checkbox',
            value: option.value,
            checked: selected.has(Number(option.value)),
            disabled: option.disabled
        });
        list.append(el('label', {
            class: 'checklist-item' + (option.disabled ? ' is-disabled' : ''),
            'data-search': plain(option.label + ' ' + (option.hint || ''))
        }, input, el('span', {}, option.label, option.hint ? el('small', {}, option.hint) : null)));
    });
    if (!options.length) {
        list.append(el('p', { class: 'checklist-empty' }, config.emptyText || 'No hay opciones.'));
    }

    const node = el('div', { class: 'checklist-wrap' });
    if (config.search) {
        const input = el('input', { type: 'search', placeholder: config.search });
        input.addEventListener('input', () => {
            const query = plain(input.value.trim());
            list.querySelectorAll('.checklist-item').forEach((item) => {
                item.hidden = !item.dataset.search.includes(query);
            });
        });
        node.append(el('label', { class: 'search-box checklist-search' }, el('span', {}, '⌕'), input));
    }
    node.append(list);
    return {
        node: node,
        values: () => Array.from(list.querySelectorAll('input:checked')).map((input) => Number(input.value))
    };
}

/**
 * Ventana con un formulario. `body` son los campos (nodos). `onSubmit(form)`
 * hace el cambio y devuelve una promesa: si falla, el error se muestra en la
 * misma ventana y no se cierra. Resuelve true si se guardó.
 */
export function openFormDialog(options) {
    return new Promise((resolve) => {
        const previousFocus = document.activeElement;
        const error = el('p', { class: 'admin-dialog-error', role: 'alert', hidden: true });
        const cancel = el('button', { type: 'button', class: 'button button-secondary' }, 'Cancelar');
        const submit = el('button', {
            type: 'submit',
            class: 'button ' + (options.tone === 'danger' ? 'button-danger' : 'button-primary')
        }, options.submitLabel || 'Guardar');
        const form = el('form', { class: 'admin-dialog-form', novalidate: options.novalidate },
            el('div', { class: 'confirm-head' },
                el('span', { class: 'confirm-icon', 'aria-hidden': 'true' }, options.icon || '＋'),
                el('div', {},
                    el('h2', { id: 'admin-dialog-title' }, options.title),
                    options.message ? el('p', { class: 'confirm-message' }, options.message) : null)),
            el('div', { class: 'admin-dialog-body' }, options.body || []),
            error,
            el('div', { class: 'confirm-actions' }, cancel, submit));
        const dialog = el('div', {
            class: 'confirm-dialog admin-dialog is-' + (options.tone === 'danger' ? 'danger' : 'primary')
                + (options.wide ? ' is-wide' : ''),
            role: 'dialog',
            'aria-modal': 'true',
            'aria-labelledby': 'admin-dialog-title'
        }, form);
        const overlay = el('div', { class: 'confirm-overlay' }, dialog);

        const close = (result) => {
            document.removeEventListener('keydown', onKey, true);
            overlay.remove();
            document.body.classList.remove('has-confirm');
            if (previousFocus && typeof previousFocus.focus === 'function') {
                previousFocus.focus();
            }
            resolve(result);
        };
        const onKey = (event) => {
            if (event.key === 'Escape' && !submit.disabled) {
                event.preventDefault();
                close(false);
            }
        };
        cancel.addEventListener('click', () => close(false));
        overlay.addEventListener('click', (event) => {
            if (event.target === overlay && !submit.disabled) {
                close(false);
            }
        });
        form.addEventListener('submit', (event) => {
            event.preventDefault();
            if (!form.reportValidity()) {
                return;
            }
            error.hidden = true;
            submit.disabled = true;
            cancel.disabled = true;
            Promise.resolve(options.onSubmit(form)).then(() => close(true)).catch((failed) => {
                error.textContent = adminError(failed);
                error.hidden = false;
                submit.disabled = false;
                cancel.disabled = false;
            });
        });
        document.addEventListener('keydown', onKey, true);
        document.body.append(overlay);
        document.body.classList.add('has-confirm');
        const first = form.querySelector('.admin-dialog-body input:not([type=checkbox]), .admin-dialog-body select, .admin-dialog-body textarea');
        (first || cancel).focus();
    });
}

/**
 * Eliminar para siempre: ventana en rojo que pide escribir el nombre exacto
 * del registro antes de habilitar el botón. Resuelve true si se eliminó.
 */
export function confirmPermanentDelete(options) {
    const input = el('input', { autocomplete: 'off', spellcheck: 'false' });
    const body = [
        options.details && options.details.length
            ? el('dl', { class: 'confirm-details' }, options.details.flatMap(([term, value]) => [el('dt', {}, term), el('dd', {}, value)]))
            : null,
        el('label', { class: 'field admin-typed-confirm' },
            el('span', {}, 'Para confirmar, escribe: ', el('strong', {}, options.name)),
            input)
    ];
    return openFormDialog({
        title: options.title,
        message: 'Esta acción no se puede deshacer. Quedará constancia de quién la hizo y cuándo.',
        icon: '!',
        tone: 'danger',
        submitLabel: 'Eliminar para siempre',
        body: body,
        onSubmit: () => {
            if (input.value.trim() !== options.name.trim()) {
                return Promise.reject(new Error('El texto no coincide con el nombre del registro.'));
            }
            return options.onConfirm();
        }
    });
}

/** Campo de formulario: field('Nombre', input, 'ayuda'). */
export function field(label, control, help, wide) {
    return el('label', { class: 'field' + (wide ? ' field-wide' : '') },
        el('span', {}, label), control, help ? el('small', {}, help) : null);
}

/** Nombre de los programas para mostrar en la tabla, separados por coma. */
export function namesOf(ids, byId) {
    return ids.map((id) => byId.get(Number(id)) || ('#' + id));
}

/** Pinta etiquetas pequeñas (programas, facultades), con "y N más" si son muchas. */
export function chips(names, max) {
    const limit = max || 4;
    if (!names.length) {
        return el('span', { class: 'muted' }, '—');
    }
    const shown = names.slice(0, limit).map((name) => el('span', { class: 'admin-chip' }, name));
    if (names.length > limit) {
        shown.push(el('span', { class: 'admin-chip is-more', title: names.slice(limit).join(', ') }, '+' + (names.length - limit)));
    }
    return el('span', { class: 'admin-chips' }, shown);
}
