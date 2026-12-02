// Roles: crear, editar permisos, desactivar; reactivar o eliminar para siempre.

import {
    adminChange, adminList, checklist, confirmPermanentDelete, el, field, formatDate,
    openFormDialog, setStatus, setupTabs
} from '../../shared/js/admin.js';
import { confirmAction } from '../../shared/js/confirm.js';
import { permissionGroup, sortPermissions } from '../../shared/js/permission-groups.js';

const root = document.querySelector('[data-admin-roles]');

if (root) {
    const csrfToken = root.dataset.csrfToken;
    const status = root.querySelector('[data-status]');
    let showTab = () => {};
    const state = { active: [], inactive: [], permissions: [] };

    const plural = (count, one, many) => count + ' ' + (count === 1 ? one : many);
    const systemBadge = (role) => role.is_system ? el('span', { class: 'admin-badge' }, 'Sistema') : null;
    const nameCell = (role) => el('td', { class: 'admin-name' },
        el('strong', {}, role.name, systemBadge(role)),
        role.description ? el('small', {}, role.description) : null);
    const emptyRow = (columns, text) => el('tr', {}, el('td', { colspan: columns, class: 'admin-loading' }, text));

    const permissionsText = (role) => role.code === 'superadmin'
        ? 'Todos, siempre'
        : plural(role.permission_ids.length, 'permiso', 'permisos');

    const render = () => {
        const active = state.active.map((role) => el('tr', {},
            nameCell(role),
            el('td', {}, el('code', {}, role.code)),
            el('td', {}, role.can_login ? 'Sí' : el('span', { class: 'admin-badge is-warning' }, 'No')),
            el('td', {}, permissionsText(role)),
            el('td', {}, String(role.account_count)),
            el('td', { class: 'admin-actions' },
                el('button', { type: 'button', class: 'text-button primary-text', onclick: () => openRole(role) }, 'Editar'),
                role.code === 'superadmin'
                    ? null
                    : el('button', { type: 'button', class: 'text-button danger-text', onclick: () => deactivate(role) }, 'Desactivar'))));

        const inactive = state.inactive.map((role) => {
            const blocked = role.is_system
                ? 'Los roles del sistema no se eliminan para siempre.'
                : role.account_count ? 'Tiene cuentas: cámbiales el rol antes de eliminarlo.' : null;
            return el('tr', {},
                nameCell(role),
                el('td', {}, el('code', {}, role.code)),
                el('td', {}, String(role.account_count)),
                el('td', {}, el('span', { class: 'inactive-state' }, el('i'), formatDate(role.deactivated_at))),
                el('td', { class: 'admin-actions' },
                    el('button', { type: 'button', class: 'text-button primary-text', onclick: () => reactivate(role) }, 'Reactivar'),
                    el('button', {
                        type: 'button', class: 'text-button danger-text', disabled: Boolean(blocked),
                        title: blocked, onclick: () => removeForever(role)
                    }, 'Eliminar para siempre')));
        });

        root.querySelector('[data-rows="active"]').replaceChildren(
            ...(active.length ? active : [emptyRow(6, 'No hay roles activos.')]));
        root.querySelector('[data-rows="inactive"]').replaceChildren(
            ...(inactive.length ? inactive : [emptyRow(5, 'No hay roles desactivados.')]));
        root.querySelector('[data-count-tab]').textContent = state.inactive.length;
    };

    const load = () => Promise.all([adminList('roles'), adminList('roles_inactive'), adminList('permissions')])
        .then(([active, inactive, permissions]) => {
            Object.assign(state, { active: active, inactive: inactive, permissions: sortPermissions(permissions) });
            render();
        });
    const done = (message) => load().then(() => setStatus(status, message, false));
    const failed = (error) => setStatus(status, error.message, true);

    /** Crear (role = null) o editar un rol. */
    function openRole(role) {
        const isSuperadmin = role && role.code === 'superadmin';
        const name = el('input', { required: true, minlength: 2, maxlength: 80, value: role ? role.name : '' });
        const description = el('textarea', { maxlength: 255 }, role && role.description ? role.description : '');
        const canLogin = el('input', { type: 'checkbox', checked: role ? role.can_login : true, disabled: isSuperadmin });
        const permissions = checklist(
            state.permissions.map((permission) => ({
                value: permission.id,
                label: permission.name,
                hint: permission.code,
                group: permissionGroup(permission.code)
            })),
            role ? role.permission_ids : [],
            { columns: true, search: 'Buscar permiso' }
        );

        const body = [
            el('div', { class: 'form-grid' },
                field('Nombre', name, role ? 'Código: ' + role.code + ' (no cambia).' : 'El código se arma con el nombre: "Coordinador de bienestar" → coordinador_de_bienestar.'),
                el('label', { class: 'admin-switch field' }, canLogin, 'Puede iniciar sesión')),
            field('Descripción (opcional)', description, null, true),
            isSuperadmin
                ? el('p', { class: 'confirm-message' }, 'El superadmin tiene todos los permisos siempre: solo se le cambian el nombre y la descripción.')
                : field('Permisos', permissions.node, 'Marca lo que este rol puede hacer.', true)
        ];

        openFormDialog({
            title: role ? 'Editar rol' : 'Crear rol',
            message: role ? role.name : 'Los roles nuevos no son del sistema: se pueden eliminar cuando ya no tengan cuentas.',
            icon: role ? '✎' : '＋',
            wide: !isSuperadmin,
            submitLabel: role ? 'Guardar cambios' : 'Crear rol',
            body: body,
            onSubmit: () => {
                const data = {
                    name: name.value.trim(),
                    description: description.value.trim() || null
                };
                if (!isSuperadmin) {
                    data.can_login = canLogin.checked;
                    data.permission_ids = permissions.values();
                }
                return adminChange(csrfToken, 'roles', role ? 'update' : 'create', role ? role.id : null, data);
            }
        }).then((saved) => {
            if (saved) {
                done(role ? 'Se guardó el rol ' + name.value.trim() + '.' : 'Se creó el rol ' + name.value.trim() + '.').catch(failed);
            }
        });
    }

    function deactivate(role) {
        confirmAction({
            title: '¿Desactivar este rol?',
            message: role.account_count
                ? 'Las ' + role.account_count + ' cuentas con este rol dejarán de iniciar sesión hasta que lo reactives o les cambies el rol.'
                : 'No se podrá asignar a cuentas nuevas. Queda en "Desactivados".',
            details: [['Rol', role.name], ['Código', role.code], ['Cuentas', String(role.account_count)]],
            confirmLabel: 'Desactivar rol'
        }).then((ok) => ok && adminChange(csrfToken, 'roles', 'deactivate', role.id)
            .then(() => done('El rol ' + role.name + ' se desactivó.'))
            .catch(failed));
    }

    function reactivate(role) {
        confirmAction({
            title: '¿Reactivar este rol?',
            message: 'Sus cuentas activas podrán volver a iniciar sesión.',
            details: [['Rol', role.name], ['Cuentas', String(role.account_count)]],
            confirmLabel: 'Reactivar',
            tone: 'primary'
        }).then((ok) => ok && adminChange(csrfToken, 'roles', 'reactivate', role.id)
            .then(() => {
                showTab('active');
                return done('El rol ' + role.name + ' está activo de nuevo.');
            })
            .catch(failed));
    }

    function removeForever(role) {
        confirmPermanentDelete({
            title: '¿Eliminar este rol para siempre?',
            name: role.code,
            details: [['Rol', role.name], ['Permisos', String(role.permission_ids.length)]],
            onConfirm: () => adminChange(csrfToken, 'roles', 'delete', role.id)
        }).then((deleted) => {
            if (deleted) {
                done('El rol ' + role.name + ' se eliminó para siempre.').catch(failed);
            }
        });
    }

    showTab = setupTabs(root);
    root.querySelector('[data-create]').addEventListener('click', () => openRole(null));
    load().catch((error) => {
        failed(error);
        root.querySelector('[data-rows="active"]').replaceChildren(emptyRow(6, 'No fue posible cargar los roles.'));
    });
}
