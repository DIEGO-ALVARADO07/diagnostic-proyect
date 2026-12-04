// Grupos para mostrar los permisos ordenados en las casillas de un rol.
// Los permisos que cree el superadmin van en "Permisos propios".

const GROUPS = [
    ['Consulta', ['view_results', 'view_participation', 'view_programs', 'view_students', 'view_courses', 'view_history']],
    ['Cursos', ['manage_courses']],
    ['Archivos y datos', ['upload_excel', 'manage_corhuila_programs', 'manage_imports', 'manage_enrollment']],
    ['Usuarios', ['read_users', 'update_users', 'create_users', 'delete_users']],
    ['Administración', ['manage_roles', 'manage_faculties', 'view_system', 'view_audit']],
    ['Perfil propio', ['read_own_profile', 'update_own_profile']]
];
const OWN = 'Permisos propios';

export function permissionGroup(code) {
    const found = GROUPS.find(([, codes]) => codes.includes(code));
    return found ? found[0] : OWN;
}

/** Permisos ordenados por grupo y, dentro de cada grupo, como en GROUPS. */
export function sortPermissions(permissions) {
    const order = GROUPS.flatMap(([, codes]) => codes);
    const groupIndex = (permission) => {
        const group = permissionGroup(permission.code);
        return group === OWN ? GROUPS.length : GROUPS.findIndex(([name]) => name === group);
    };
    return permissions.slice().sort((a, b) => groupIndex(a) - groupIndex(b)
        || (order.indexOf(a.code) - order.indexOf(b.code))
        || a.name.localeCompare(b.name, 'es'));
}
