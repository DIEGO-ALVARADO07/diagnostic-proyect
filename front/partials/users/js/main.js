// Usuarios: activas (editar, desactivar) y desactivadas (reactivar, eliminar
// para siempre). Solo superadmin.

import {
    adminChange, adminList, chips, confirmPermanentDelete, el, field, formatDate,
    namesOf, openFormDialog, plain, setStatus, setupTabs
} from '../../shared/js/admin.js';
import { accountScope, programsFrom, scopeProblem, SCOPE_BY_ROLE } from '../../shared/js/account-scope.js';
import { confirmAction } from '../../shared/js/confirm.js';

const root = document.querySelector('[data-admin-users]');

if (root) {
    const csrfToken = root.dataset.csrfToken;
    const currentUserId = Number(root.dataset.currentUser);
    const status = root.querySelector('[data-status]');
    let showTab = () => {};
    const search = root.querySelector('[data-search]');
    const roleFilter = root.querySelector('[data-role-filter]');
    const state = { active: [], inactive: [], roles: [], faculties: [], programs: [] };
    const facultyNames = new Map();
    const programNames = new Map();

    const scopeOf = (user) => {
        if (user.faculty_ids.length) {
            return chips(namesOf(user.faculty_ids, facultyNames));
        }
        if (user.program_ids.length) {
            return chips(namesOf(user.program_ids, programNames));
        }
        return el('span', { class: 'muted' }, '—');
    };

    const person = (user) => el('td', {},
        el('div', { class: 'person-cell' },
            el('span', { class: 'table-avatar' }, (user.full_name || user.username || 'U').charAt(0).toUpperCase()),
            el('span', {}, el('strong', {}, user.full_name), el('small', {}, user.email))));

    const roleBadge = (user) => el('span', { class: 'role-badge role-' + user.role }, user.role_name || user.role);

    const matches = (user) => {
        const query = plain(search.value.trim());
        const text = plain(user.full_name + ' ' + user.email + ' ' + user.username);
        return text.includes(query) && (!roleFilter.value || user.role === roleFilter.value);
    };

    const emptyRow = (columns, text) => el('tr', {}, el('td', { colspan: columns, class: 'admin-loading' }, text));

    const render = () => {
        const activeRows = state.active.filter(matches).map((user) => {
            const own = user.id === currentUserId;
            return el('tr', {},
                person(user),
                el('td', {}, user.username),
                el('td', {}, roleBadge(user)),
                el('td', {}, scopeOf(user)),
                el('td', { class: 'admin-actions' },
                    el('button', { type: 'button', class: 'text-button primary-text', onclick: () => edit(user) }, 'Editar'),
                    own
                        ? el('span', { class: 'muted admin-badge' }, 'Tu cuenta')
                        : el('button', { type: 'button', class: 'text-button danger-text', onclick: () => deactivate(user) }, 'Desactivar')));
        });
        const inactiveRows = state.inactive.filter(matches).map((user) => el('tr', {},
            person(user),
            el('td', {}, user.username),
            el('td', {}, roleBadge(user)),
            el('td', {}, el('span', { class: 'inactive-state' }, el('i'), formatDate(user.deactivated_at))),
            el('td', { class: 'admin-actions' },
                el('button', { type: 'button', class: 'text-button primary-text', onclick: () => reactivate(user) }, 'Reactivar'),
                el('button', { type: 'button', class: 'text-button danger-text', onclick: () => removeForever(user) }, 'Eliminar para siempre'))));

        root.querySelector('[data-rows="active"]').replaceChildren(
            ...(activeRows.length ? activeRows : [emptyRow(5, 'No hay cuentas activas con ese filtro.')]));
        root.querySelector('[data-rows="inactive"]').replaceChildren(
            ...(inactiveRows.length ? inactiveRows : [emptyRow(5, 'No hay cuentas desactivadas.')]));

        root.querySelector('[data-count="active"]').textContent = state.active.length;
        root.querySelector('[data-count="inactive"]').textContent = state.inactive.length;
        root.querySelector('[data-count="scoped"]').textContent = state.active
            .filter((user) => user.faculty_ids.length || user.program_ids.length).length;
        root.querySelector('[data-count-tab]').textContent = state.inactive.length;
    };

    const fillRoleFilter = () => {
        const selected = roleFilter.value;
        const codes = new Map(state.roles.map((role) => [role.code, role.name]));
        [...state.active, ...state.inactive].forEach((user) => codes.set(user.role, user.role_name || user.role));
        roleFilter.replaceChildren(el('option', { value: '' }, 'Todos los roles'),
            ...Array.from(codes, ([code, name]) => el('option', { value: code }, name)));
        roleFilter.value = codes.has(selected) ? selected : '';
    };

    const load = () => Promise.all([
        adminList('users'), adminList('users_inactive'), adminList('roles'),
        adminList('faculties'), adminList('programs')
    ]).then(([active, inactive, roles, faculties, catalog]) => {
        Object.assign(state, {
            active: active, inactive: inactive, roles: roles,
            faculties: faculties, programs: programsFrom(catalog)
        });
        faculties.forEach((faculty) => facultyNames.set(faculty.id, faculty.name));
        state.programs.forEach((program) => programNames.set(program.id, program.name));
        fillRoleFilter();
        render();
    });

    const done = (message) => load().then(() => setStatus(status, message, false));
    const failed = (error) => setStatus(status, error.message, true);

    /** "laura@x.edu" → "l***@x.edu". */
    const maskEmail = (value) => {
        const [name, domain] = String(value || '').split('@');
        return domain ? name.charAt(0) + '***@' + domain : '***';
    };

    /**
     * Contraseña de otra cuenta, en tres pasos y sin escribirla directamente:
     * "Cambiar contraseña" envía un código al correo de la persona → ella se lo
     * dicta al superadmin → con el código verificado se pone la nueva. La API
     * cierra las sesiones de esa cuenta.
     */
    function passwordSection(user) {
        const message = el('p', { class: 'admin-password-status', role: 'status', 'aria-live': 'polite' });
        const say = (text, isError) => {
            message.textContent = text || '';
            message.classList.toggle('is-error', Boolean(isError));
        };
        // Enter en estos campos no debe enviar el formulario de la ventana.
        const noSubmit = (input) => {
            input.addEventListener('keydown', (event) => {
                if (event.key === 'Enter') {
                    event.preventDefault();
                }
            });
            return input;
        };
        const send = el('button', { type: 'button', class: 'button button-secondary' }, 'Cambiar contraseña');
        const code = noSubmit(el('input', { inputmode: 'numeric', maxlength: 6, autocomplete: 'off', placeholder: 'Código de 6 dígitos', 'aria-label': 'Código que llegó al correo' }));
        const verify = el('button', { type: 'button', class: 'button button-secondary' }, 'Verificar código');
        const codeRow = el('div', { class: 'admin-password-row', hidden: true }, code, verify);
        const first = noSubmit(el('input', { type: 'password', maxlength: 256, autocomplete: 'new-password', placeholder: 'Contraseña nueva (mínimo 12)', 'aria-label': 'Contraseña nueva' }));
        const second = noSubmit(el('input', { type: 'password', maxlength: 256, autocomplete: 'new-password', placeholder: 'Repite la contraseña', 'aria-label': 'Repite la contraseña' }));
        const save = el('button', { type: 'button', class: 'button button-primary' }, 'Guardar contraseña');
        const passwordRow = el('div', { class: 'admin-password-row', hidden: true }, first, second, save);
        let verifiedCode = '';

        const busy = (button, text, work) => {
            const label = button.textContent;
            button.disabled = true;
            button.textContent = text;
            return work().finally(() => {
                button.disabled = false;
                // Si el paso cambió el texto (por ejemplo, "Enviar otro código"), se respeta.
                if (button.textContent === text) {
                    button.textContent = label;
                }
            });
        };

        send.addEventListener('click', () => busy(send, 'Enviando…', () =>
            adminChange(csrfToken, 'users', 'password_code', user.id).then((result) => {
                say(result.message || 'Enviamos el código.');
                verifiedCode = '';
                code.value = '';
                codeRow.hidden = false;
                passwordRow.hidden = true;
                send.textContent = 'Enviar otro código';
                code.focus();
            }).catch((error) => say(error.message, true))));

        verify.addEventListener('click', () => {
            const value = code.value.replace(/\D/g, '');
            if (value.length !== 6) {
                say('Escribe los 6 dígitos que le llegaron a la persona.', true);
                return;
            }
            busy(verify, 'Verificando…', () =>
                adminChange(csrfToken, 'users', 'password_verify', user.id, { code: value }).then(() => {
                    verifiedCode = value;
                    say('Código correcto. Escribe la contraseña nueva dos veces.');
                    codeRow.hidden = true;
                    passwordRow.hidden = false;
                    first.focus();
                }).catch((error) => say(error.message, true)));
        });

        save.addEventListener('click', () => {
            if (first.value.length < 12) {
                say('La contraseña debe tener al menos 12 caracteres.', true);
                return;
            }
            if (first.value !== second.value) {
                say('Las dos contraseñas no coinciden.', true);
                return;
            }
            busy(save, 'Guardando…', () =>
                adminChange(csrfToken, 'users', 'password_reset', user.id, { code: verifiedCode, password: first.value })
                    .then(() => {
                        say('Listo: la contraseña de ' + user.full_name + ' se cambió y se cerraron sus sesiones.');
                        passwordRow.hidden = true;
                        first.value = '';
                        second.value = '';
                        send.textContent = 'Cambiar contraseña';
                    }).catch((error) => say(error.message, true)));
        });

        return el('div', { class: 'field field-wide admin-password' },
            el('span', {}, 'Contraseña'),
            el('small', {}, 'Le llega un código al correo de la persona (' + maskEmail(user.email) + '). Pídele que te lo dicte; con él podrás poner la contraseña nueva.'),
            el('div', { class: 'admin-password-row' }, send),
            codeRow,
            passwordRow,
            message);
    }

    function edit(user) {
        const own = user.id === currentUserId;
        const lockedRole = own || user.role === 'superadmin';
        const fullName = el('input', { name: 'full_name', required: true, maxlength: 200, value: user.full_name });
        const email = el('input', { name: 'email', type: 'email', required: true, maxlength: 255, value: user.email });
        const username = el('input', {
            name: 'username', required: true, minlength: 3, maxlength: 80,
            // El guion va escapado: los navegadores evalúan pattern con la bandera v.
            pattern: '[A-Za-z0-9._\\-]+', value: user.username, disabled: own
        });
        const scope = lockedRole ? null : accountScope(state, user);

        const body = [el('div', { class: 'form-grid' },
            field('Nombre completo', fullName),
            field('Correo electrónico', email),
            field('Nombre de usuario', username, own ? 'No puedes cambiar tu propio usuario.' : null),
            scope ? scope.roleField : field('Rol', el('input', { value: user.role_name || user.role, disabled: true }),
                own ? 'No puedes cambiar tu propio rol.' : 'El rol de un superadmin no se cambia.'),
            // La propia se cambia desde Mi perfil; la de otra cuenta, con el
            // código que le llega a esa persona.
            own
                ? field('Contraseña', el('p', { class: 'muted' }, 'La tuya se cambia desde Mi perfil, con un código que llega a tu correo.'), null, true)
                : passwordSection(user))];
        if (scope) {
            body.push(scope.scopeNode);
        }

        openFormDialog({
            title: 'Editar cuenta',
            message: user.full_name + ' · ' + user.username,
            icon: '✎',
            wide: Boolean(scope),
            submitLabel: 'Guardar cambios',
            body: body,
            onSubmit: () => {
                const changes = {};
                if (fullName.value.trim() !== user.full_name) {
                    changes.full_name = fullName.value.trim();
                }
                if (email.value.trim().toLocaleLowerCase() !== user.email) {
                    changes.email = email.value.trim();
                }
                if (!own && username.value.trim().toLocaleLowerCase() !== user.username) {
                    changes.username = username.value.trim();
                }
                if (scope) {
                    const value = scope.value();
                    const problem = scopeProblem(value);
                    if (problem) {
                        return Promise.reject(new Error(problem));
                    }
                    const sameIds = (a, b) => a.length === b.length && a.every((id) => b.includes(id));
                    const kind = SCOPE_BY_ROLE[value.role];
                    if (value.role !== user.role) {
                        // Rol nuevo: se envía todo el alcance (el que no aplica, vacío).
                        Object.assign(changes, value);
                    } else if (kind === 'faculties' && !sameIds(value.faculty_ids, user.faculty_ids)) {
                        changes.faculty_ids = value.faculty_ids;
                    } else if (kind === 'programs' && !sameIds(value.program_ids, user.program_ids)) {
                        changes.program_ids = value.program_ids;
                    }
                }
                if (!Object.keys(changes).length) {
                    return Promise.reject(new Error('No cambiaste ningún dato.'));
                }
                return adminChange(csrfToken, 'users', 'update', user.id, changes);
            }
        }).then((saved) => {
            if (saved) {
                done('Se guardaron los cambios de ' + user.full_name + '.').catch(failed);
            }
        });
    }

    function deactivate(user) {
        confirmAction({
            title: '¿Desactivar esta cuenta?',
            message: 'La persona pierde el acceso y sus sesiones se cierran. La cuenta queda en "Desactivadas", donde puedes reactivarla o eliminarla para siempre.',
            details: [['Persona', user.full_name], ['Usuario', user.username], ['Rol', user.role_name || user.role]],
            confirmLabel: 'Desactivar cuenta'
        }).then((ok) => ok && adminChange(csrfToken, 'users', 'deactivate', user.id)
            .then(() => done('La cuenta de ' + user.full_name + ' se desactivó.'))
            .catch(failed));
    }

    function reactivate(user) {
        confirmAction({
            title: '¿Reactivar esta cuenta?',
            message: 'La persona podrá volver a iniciar sesión con su contraseña de antes.',
            details: [['Persona', user.full_name], ['Usuario', user.username]],
            confirmLabel: 'Reactivar',
            tone: 'primary'
        }).then((ok) => ok && adminChange(csrfToken, 'users', 'reactivate', user.id)
            .then(() => {
                showTab('active');
                return done('La cuenta de ' + user.full_name + ' está activa de nuevo.');
            })
            .catch(failed));
    }

    function removeForever(user) {
        confirmPermanentDelete({
            title: '¿Eliminar esta cuenta para siempre?',
            name: user.username,
            details: [['Persona', user.full_name], ['Correo', user.email], ['Rol', user.role_name || user.role]],
            onConfirm: () => adminChange(csrfToken, 'users', 'delete', user.id)
        }).then((deleted) => {
            if (deleted) {
                done('La cuenta de ' + user.full_name + ' se eliminó para siempre.').catch(failed);
            }
        });
    }

    showTab = setupTabs(root);
    search.addEventListener('input', render);
    roleFilter.addEventListener('change', render);
    load().catch((error) => {
        failed(error);
        root.querySelector('[data-rows="active"]').replaceChildren(emptyRow(5, 'No fue posible cargar las cuentas.'));
    });
}
