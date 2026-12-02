// Rol y alcance de una cuenta, para Crear cuenta y Editar usuario.
//
// - Decano: una o varias facultades.
// - Director de programa: uno o varios programas.
// - Los demás roles no llevan alcance.
// La API aplica las mismas reglas; aquí solo se muestran los campos que tocan.

import { checklist, el, field } from './admin.js';

export const SCOPE_BY_ROLE = {
    decano: 'faculties',
    director_programa: 'programs'
};

/** Programas del catálogo como [{id, name}] (sin "Sin programa"). */
export function programsFrom(catalog) {
    return (catalog.programs || [])
        .map((program) => ({ id: Number(program.program_id), name: program.name }))
        .filter((program) => Number.isInteger(program.id) && program.id > 0);
}

/**
 * Arma el select de rol y las listas de facultades y programas.
 * data: {roles, faculties, programs}; initial: {role, faculty_ids, program_ids}.
 * Devuelve {roleField, scopeNode, value()}.
 */
export function accountScope(data, initial) {
    const start = initial || {};
    // El superadmin no se asigna desde la pantalla.
    const roles = data.roles.filter((role) => role.code !== 'superadmin' && role.can_login);
    const select = el('select', { name: 'role', required: true },
        roles.map((role) => el('option', { value: role.code, selected: role.code === start.role }, role.name)));
    if (!start.role) {
        select.prepend(el('option', { value: '', selected: true }, 'Elige un rol'));
    } else if (!roles.some((role) => role.code === start.role)) {
        // Al editar una cuenta cuyo rol está desactivado o no inicia sesión,
        // se conserva ese rol para no cambiarlo sin querer.
        select.prepend(el('option', { value: start.role }, (start.role_name || start.role) + ' (actual)'));
        select.value = start.role;
    }

    const faculties = checklist(
        data.faculties.map((faculty) => ({
            value: faculty.id,
            label: faculty.name,
            hint: faculty.programs.length + (faculty.programs.length === 1 ? ' programa' : ' programas')
        })),
        start.faculty_ids,
        { emptyText: 'Aún no hay facultades activas. Créalas en Seguridad → Facultades.' }
    );
    const programs = checklist(
        data.programs.map((program) => ({ value: program.id, label: program.name })),
        start.program_ids,
        { search: 'Buscar programa', columns: true }
    );
    const facultiesField = field('Facultades del decano', faculties.node, 'Marca una o varias. Verá los programas de esas facultades.', true);
    const programsField = field('Programas que dirige', programs.node, 'Marca uno o varios.', true);
    const scopeNode = el('div', { class: 'form-grid admin-scope' }, facultiesField, programsField);

    const refresh = () => {
        const scope = SCOPE_BY_ROLE[select.value];
        facultiesField.hidden = scope !== 'faculties';
        programsField.hidden = scope !== 'programs';
    };
    select.addEventListener('change', refresh);
    refresh();

    return {
        roleField: field('Rol', select),
        scopeNode: scopeNode,
        value: () => {
            const scope = SCOPE_BY_ROLE[select.value];
            return {
                role: select.value,
                faculty_ids: scope === 'faculties' ? faculties.values() : [],
                program_ids: scope === 'programs' ? programs.values() : []
            };
        }
    };
}

/** Valida en pantalla lo mismo que la API, para avisar antes de enviar. */
export function scopeProblem(value) {
    if (value.role === 'decano' && !value.faculty_ids.length) {
        return 'Un decano necesita al menos una facultad.';
    }
    if (value.role === 'director_programa' && !value.program_ids.length) {
        return 'Un director de programa necesita al menos un programa.';
    }
    return null;
}
