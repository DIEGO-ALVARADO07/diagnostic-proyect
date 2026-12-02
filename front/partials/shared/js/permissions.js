// Permisos de la cuenta, para mostrar u ocultar botones en las pantallas.
//
// index.php los deja en <body data-permissions="view_results upload_excel …">
// (el superadmin aparece como "superadmin"). Solo deciden qué se muestra: la
// API vuelve a revisar el permiso en cada cambio.

const granted = new Set((document.body.dataset.permissions || '').split(' ').filter(Boolean));

/** ¿La cuenta tiene el permiso? El superadmin los tiene todos. */
export function can(permission) {
    return granted.has('superadmin') || granted.has(permission);
}
