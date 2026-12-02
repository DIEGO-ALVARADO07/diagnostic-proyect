// Facultades: crear, editar nombre y programas, desactivar; reactivar o
// eliminar para siempre. Solo superadmin.

import {
    adminChange, adminList, checklist, chips, confirmPermanentDelete, el, field,
    formatDate, openFormDialog, setStatus, setupTabs
} from '../../shared/js/admin.js';
import { programsFrom } from '../../shared/js/account-scope.js';
import { confirmAction } from '../../shared/js/confirm.js';

const root = document.querySelector('[data-admin-faculties]');

if (root) {
    const csrfToken = root.dataset.csrfToken;
    const status = root.querySelector('[data-status]');
    let showTab = () => {};
    const state = { active: [], inactive: [], programs: [] };

    const programNames = (faculty) => faculty.programs.map((program) => program.name);
    const emptyRow = (columns, text) => el('tr', {}, el('td', { colspan: columns, class: 'admin-loading' }, text));
    const deans = (faculty) => faculty.account_count
        ? String(faculty.account_count)
        : el('span', { class: 'muted' }, 'Sin decano');

    /** Programa → facultad que lo tiene (activa o desactivada). */
    const owners = () => {
        const map = new Map();
        state.active.concat(state.inactive).forEach((faculty) => {
            faculty.programs.forEach((program) => map.set(program.id, faculty));
        });
        return map;
    };

    const render = () => {
        const active = state.active.map((faculty) => el('tr', {},
            el('td', { class: 'admin-name' }, el('strong', {}, faculty.name)),
            el('td', {}, chips(programNames(faculty), 5)),
            el('td', {}, deans(faculty)),
            el('td', { class: 'admin-actions' },
                el('button', { type: 'button', class: 'text-button primary-text', onclick: () => openFaculty(faculty) }, 'Editar'),
                el('button', { type: 'button', class: 'text-button danger-text', onclick: () => deactivate(faculty) }, 'Desactivar'))));

        const inactive = state.inactive.map((faculty) => {
            const blocked = faculty.account_count
                ? 'Tiene decanos vinculados: quítales esta facultad antes de eliminarla.'
                : null;
            return el('tr', {},
                el('td', { class: 'admin-name' }, el('strong', {}, faculty.name)),
                el('td', {}, chips(programNames(faculty), 5)),
                el('td', {}, deans(faculty)),
                el('td', {}, el('span', { class: 'inactive-state' }, el('i'), formatDate(faculty.deactivated_at))),
                el('td', { class: 'admin-actions' },
                    el('button', { type: 'button', class: 'text-button primary-text', onclick: () => reactivate(faculty) }, 'Reactivar'),
                    el('button', {
                        type: 'button', class: 'text-button danger-text', disabled: Boolean(blocked),
                        title: blocked, onclick: () => removeForever(faculty)
                    }, 'Eliminar para siempre')));
        });

        root.querySelector('[data-rows="active"]').replaceChildren(
            ...(active.length ? active : [emptyRow(4, 'Aún no hay facultades. Crea la primera con "Crear facultad".')]));
        root.querySelector('[data-rows="inactive"]').replaceChildren(
            ...(inactive.length ? inactive : [emptyRow(5, 'No hay facultades desactivadas.')]));

        const assigned = owners();
        root.querySelector('[data-count="faculties"]').textContent = state.active.length;
        root.querySelector('[data-count="assigned"]').textContent = state.programs.filter((p) => assigned.has(p.id)).length;
        root.querySelector('[data-count="free"]').textContent = state.programs.filter((p) => !assigned.has(p.id)).length;
        root.querySelector('[data-count-tab]').textContent = state.inactive.length;
    };

    const load = () => Promise.all([adminList('faculties'), adminList('faculties_inactive'), adminList('programs')])
        .then(([active, inactive, catalog]) => {
            Object.assign(state, { active: active, inactive: inactive, programs: programsFrom(catalog) });
            render();
        });
    const done = (message) => load().then(() => setStatus(status, message, false));
    const failed = (error) => setStatus(status, error.message, true);

    /** Crear (faculty = null) o editar una facultad. */
    function openFaculty(faculty) {
        const taken = owners();
        const name = el('input', { required: true, minlength: 2, maxlength: 150, value: faculty ? faculty.name : '', placeholder: 'Ej. Facultad de Ingeniería' });
        // Los programas de otra facultad aparecen bloqueados con su nombre.
        const programs = checklist(
            state.programs.map((program) => {
                const owner = taken.get(program.id);
                const other = owner && (!faculty || owner.id !== faculty.id);
                return {
                    value: program.id,
                    label: program.name,
                    disabled: other,
                    hint: other ? 'En ' + owner.name + (owner.is_active ? '' : ' (desactivada)') : null
                };
            }),
            faculty ? faculty.programs.map((program) => program.id) : [],
            { search: 'Buscar programa', columns: true, emptyText: 'No hay programas activos todavía.' }
        );
        openFormDialog({
            title: faculty ? 'Editar facultad' : 'Crear facultad',
            message: faculty ? faculty.name : 'Luego vincula a sus decanos desde Usuarios o Crear cuenta.',
            icon: faculty ? '✎' : '＋',
            wide: true,
            submitLabel: faculty ? 'Guardar cambios' : 'Crear facultad',
            body: [
                field('Nombre', name, 'No se repite, sin importar tildes ni mayúsculas.'),
                field('Programas', programs.node, 'Marca los programas de esta facultad.', true)
            ],
            onSubmit: () => adminChange(csrfToken, 'faculties', faculty ? 'update' : 'create',
                faculty ? faculty.id : null,
                { name: name.value.trim(), program_ids: programs.values() })
        }).then((saved) => {
            if (saved) {
                done((faculty ? 'Se guardó la facultad ' : 'Se creó la facultad ') + name.value.trim() + '.').catch(failed);
            }
        });
    }

    function deactivate(faculty) {
        confirmAction({
            title: '¿Desactivar esta facultad?',
            message: 'Conserva sus programas y sus decanos. Queda en "Desactivadas", donde puedes reactivarla o eliminarla para siempre.',
            details: [['Facultad', faculty.name], ['Programas', String(faculty.programs.length)], ['Decanos', String(faculty.account_count)]],
            confirmLabel: 'Desactivar facultad'
        }).then((ok) => ok && adminChange(csrfToken, 'faculties', 'deactivate', faculty.id)
            .then(() => done('La facultad ' + faculty.name + ' se desactivó.'))
            .catch(failed));
    }

    function reactivate(faculty) {
        confirmAction({
            title: '¿Reactivar esta facultad?',
            details: [['Facultad', faculty.name], ['Programas', String(faculty.programs.length)]],
            confirmLabel: 'Reactivar',
            tone: 'primary'
        }).then((ok) => ok && adminChange(csrfToken, 'faculties', 'reactivate', faculty.id)
            .then(() => {
                showTab('active');
                return done('La facultad ' + faculty.name + ' está activa de nuevo.');
            })
            .catch(failed));
    }

    function removeForever(faculty) {
        confirmPermanentDelete({
            title: '¿Eliminar esta facultad para siempre?',
            name: faculty.name,
            details: [['Programas que quedan sin facultad', String(faculty.programs.length)]],
            onConfirm: () => adminChange(csrfToken, 'faculties', 'delete', faculty.id)
        }).then((deleted) => {
            if (deleted) {
                done('La facultad ' + faculty.name + ' se eliminó para siempre.').catch(failed);
            }
        });
    }

    showTab = setupTabs(root);
    root.querySelector('[data-create]').addEventListener('click', () => openFaculty(null));
    load().catch((error) => {
        failed(error);
        root.querySelector('[data-rows="active"]').replaceChildren(emptyRow(4, 'No fue posible cargar las facultades.'));
    });
}
