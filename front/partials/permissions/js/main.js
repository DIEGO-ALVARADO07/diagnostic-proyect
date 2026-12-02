// Permisos: crear y renombrar; desactivar, reactivar o eliminar para siempre
// los propios. Los del sistema solo se renombran.

import {
    adminChange, adminList, chips, confirmPermanentDelete, el, field, formatDate,
    openFormDialog, setStatus, setupTabs
} from '../../shared/js/admin.js';
import { confirmAction } from '../../shared/js/confirm.js';
import { permissionGroup, sortPermissions } from '../../shared/js/permission-groups.js';

const root = document.querySelector('[data-admin-permissions]');

if (root) {
    const csrfToken = root.dataset.csrfToken;
    const status = root.querySelector('[data-status]');
    let showTab = () => {};
    const state = { active: [], inactive: [], roles: [] };

    // El superadmin tiene todos los permisos siempre: no se lista aquí.
    const rolesWith = (permission) => state.roles
        .filter((role) => role.code !== 'superadmin' && role.permission_ids.includes(permission.id))
        .map((role) => role.name + (role.is_active ? '' : ' (desactivado)'));

    const nameCell = (permission) => el('td', { class: 'admin-name' },
        el('strong', {}, permission.name, permission.is_system ? el('span', { class: 'admin-badge' }, 'Sistema') : null),
        permission.description ? el('small', {}, permission.description) : null);
    const emptyRow = (columns, text) => el('tr', {}, el('td', { colspan: columns, class: 'admin-loading' }, text));

    const render = () => {
        const active = state.active.map((permission) => el('tr', {},
            nameCell(permission),
            el('td', {}, el('code', {}, permission.code)),
            el('td', {}, permissionGroup(permission.code)),
            el('td', {}, chips(rolesWith(permission), 3)),
            el('td', { class: 'admin-actions' },
                el('button', { type: 'button', class: 'text-button primary-text', onclick: () => openPermission(permission) }, 'Editar'),
                permission.is_system
                    ? null
                    : el('button', { type: 'button', class: 'text-button danger-text', onclick: () => deactivate(permission) }, 'Desactivar'))));

        const inactive = state.inactive.map((permission) => {
            const holders = rolesWith(permission);
            const blocked = holders.length ? 'Quítalo primero de: ' + holders.join(', ') + '.' : null;
            return el('tr', {},
                nameCell(permission),
                el('td', {}, el('code', {}, permission.code)),
                el('td', {}, chips(holders, 3)),
                el('td', {}, el('span', { class: 'inactive-state' }, el('i'), formatDate(permission.deactivated_at))),
                el('td', { class: 'admin-actions' },
                    el('button', { type: 'button', class: 'text-button primary-text', onclick: () => reactivate(permission) }, 'Reactivar'),
                    el('button', {
                        type: 'button', class: 'text-button danger-text', disabled: Boolean(blocked),
                        title: blocked, onclick: () => removeForever(permission)
                    }, 'Eliminar para siempre')));
        });

        root.querySelector('[data-rows="active"]').replaceChildren(
            ...(active.length ? active : [emptyRow(5, 'No hay permisos activos.')]));
        root.querySelector('[data-rows="inactive"]').replaceChildren(
            ...(inactive.length ? inactive : [emptyRow(5, 'No hay permisos desactivados.')]));
        root.querySelector('[data-count-tab]').textContent = state.inactive.length;
    };

    const load = () => Promise.all([
        adminList('permissions'), adminList('permissions_inactive'),
        adminList('roles'), adminList('roles_inactive')
    ]).then(([active, inactive, roles, inactiveRoles]) => {
        Object.assign(state, {
            active: sortPermissions(active),
            inactive: inactive,
            roles: roles.concat(inactiveRoles)
        });
        render();
    });
    const done = (message) => load().then(() => setStatus(status, message, false));
    const failed = (error) => setStatus(status, error.message, true);

    /** Crear (permission = null) o renombrar un permiso. */
    function openPermission(permission) {
        const name = el('input', { required: true, minlength: 2, maxlength: 120, value: permission ? permission.name : '' });
        const description = el('textarea', { maxlength: 255 }, permission && permission.description ? permission.description : '');
        openFormDialog({
            title: permission ? 'Editar permiso' : 'Crear permiso',
            message: permission
                ? 'Código: ' + permission.code + ' (no cambia).'
                : 'Un permiso propio sirve para marcar roles. Para que una pantalla lo revise hace falta programarlo.',
            icon: permission ? '✎' : '＋',
            submitLabel: permission ? 'Guardar cambios' : 'Crear permiso',
            body: [
                field('Nombre', name, permission ? null : 'El código se arma con el nombre: "Ver reportes" → ver_reportes.'),
                field('Descripción (opcional)', description)
            ],
            onSubmit: () => adminChange(csrfToken, 'permissions', permission ? 'update' : 'create',
                permission ? permission.id : null,
                { name: name.value.trim(), description: description.value.trim() || null })
        }).then((saved) => {
            if (saved) {
                done(permission ? 'Se guardó el permiso.' : 'Se creó el permiso ' + name.value.trim() + '.').catch(failed);
            }
        });
    }

    function deactivate(permission) {
        confirmAction({
            title: '¿Desactivar este permiso?',
            message: 'Ya no se podrá asignar a roles. Los roles que lo tienen lo conservan hasta que se lo quites.',
            details: [['Permiso', permission.name], ['Código', permission.code]],
            confirmLabel: 'Desactivar permiso'
        }).then((ok) => ok && adminChange(csrfToken, 'permissions', 'deactivate', permission.id)
            .then(() => done('El permiso ' + permission.name + ' se desactivó.'))
            .catch(failed));
    }

    function reactivate(permission) {
        confirmAction({
            title: '¿Reactivar este permiso?',
            details: [['Permiso', permission.name], ['Código', permission.code]],
            confirmLabel: 'Reactivar',
            tone: 'primary'
        }).then((ok) => ok && adminChange(csrfToken, 'permissions', 'reactivate', permission.id)
            .then(() => {
                showTab('active');
                return done('El permiso ' + permission.name + ' está activo de nuevo.');
            })
            .catch(failed));
    }

    function removeForever(permission) {
        confirmPermanentDelete({
            title: '¿Eliminar este permiso para siempre?',
            name: permission.code,
            details: [['Permiso', permission.name]],
            onConfirm: () => adminChange(csrfToken, 'permissions', 'delete', permission.id)
        }).then((deleted) => {
            if (deleted) {
                done('El permiso ' + permission.name + ' se eliminó para siempre.').catch(failed);
            }
        });
    }

    showTab = setupTabs(root);
    root.querySelector('[data-create]').addEventListener('click', () => openPermission(null));
    load().catch((error) => {
        failed(error);
        root.querySelector('[data-rows="active"]').replaceChildren(emptyRow(5, 'No fue posible cargar los permisos.'));
    });
}
