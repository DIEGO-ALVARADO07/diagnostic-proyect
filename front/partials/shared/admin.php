<?php
/**
 * Proxy de las pantallas de Seguridad (solo superadmin).
 *
 * Consultas:  GET  ?resource=users|users_inactive|roles|roles_inactive|
 *                            permissions|permissions_inactive|
 *                            faculties|faculties_inactive|programs
 * Cambios:    POST ?resource=change  con JSON {entity, action, id, data}
 *             entity: users|roles|permissions|faculties
 *             action: create|update|deactivate|reactivate|delete
 *             y, solo en users, password_code|password_verify|password_reset:
 *             la contraseña de otra cuenta se cambia con el código que le
 *             llega a esa persona (ella se lo dicta al superadmin).
 *
 * Solo deja pasar esta lista fija de rutas y, en cada entidad, los campos que
 * la API acepta. La API vuelve a revisar todo (permisos, reglas y formatos).
 */
require_once __DIR__ . '/../../api_client.php';

header('Content-Type: application/json; charset=utf-8');
verificarAutenticacion();

function adminJson(int $status, array $data): void {
    http_response_code($status);
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_INVALID_UTF8_SUBSTITUTE);
    exit;
}

/** Reenvía la respuesta de la API; un 204 (sin cuerpo) se vuelve {"ok": true}. */
function adminForward(array $respuesta): void {
    if (!empty($respuesta['error'])) {
        adminJson(502, ['detail' => 'No fue posible comunicarse con la API. Verifica que el servicio esté disponible.']);
    }
    if ($respuesta['status'] === 204) {
        adminJson(200, ['ok' => true]);
    }
    adminJson(
        $respuesta['status'] ?: 502,
        is_array($respuesta['data']) ? $respuesta['data'] : ['detail' => 'La API devolvió una respuesta inválida.']
    );
}

if (($_SESSION['user']['role'] ?? '') !== 'superadmin') {
    adminJson(403, ['detail' => 'Solo el superadmin administra la seguridad.']);
}

$resource = $_GET['resource'] ?? '';
if (!is_string($resource)) {
    adminJson(400, ['detail' => 'La solicitud no es válida.']);
}

const ADMIN_LISTS = [
    'users' => ['users', ['limit' => 100]],
    'users_inactive' => ['users/inactive', ['limit' => 100]],
    'roles' => ['roles', []],
    'roles_inactive' => ['roles/inactive', []],
    'permissions' => ['permissions', []],
    'permissions_inactive' => ['permissions/inactive', []],
    'faculties' => ['faculties', []],
    'faculties_inactive' => ['faculties/inactive', []],
    'programs' => ['excel/dashboard/catalog/programs', []],
];

// Campos que cada entidad puede enviar, con su tipo.
const ADMIN_FIELDS = [
    'users' => [
        'username' => 'string', 'email' => 'string', 'full_name' => 'string',
        'password' => 'string', 'role' => 'string',
        'faculty_ids' => 'ids', 'program_ids' => 'ids',
    ],
    'roles' => [
        'name' => 'string', 'description' => 'nullable_string',
        'can_login' => 'bool', 'permission_ids' => 'ids',
    ],
    'permissions' => ['name' => 'string', 'description' => 'nullable_string'],
    'faculties' => ['name' => 'string', 'program_ids' => 'ids'],
];

if ($_SERVER['REQUEST_METHOD'] === 'GET') {
    if (!isset(ADMIN_LISTS[$resource])) {
        adminJson(404, ['detail' => 'La consulta solicitada no existe.']);
    }
    [$endpoint, $params] = ADMIN_LISTS[$resource];
    adminForward(llamarBackend('GET', $endpoint, $params));
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST' || $resource !== 'change') {
    adminJson(405, ['detail' => 'La solicitud no es válida.']);
}

$csrf = $_SERVER['HTTP_X_CSRF_TOKEN'] ?? '';
if (!is_string($csrf) || empty($_SESSION['csrf_token']) || !hash_equals($_SESSION['csrf_token'], $csrf)) {
    adminJson(403, ['detail' => 'La sesión del formulario venció. Actualiza la página e inténtalo de nuevo.']);
}

$payload = json_decode(file_get_contents('php://input'), true);
if (!is_array($payload)) {
    adminJson(400, ['detail' => 'La solicitud no es válida.']);
}

$entity = $payload['entity'] ?? '';
$action = $payload['action'] ?? '';
if (!is_string($entity) || !isset(ADMIN_FIELDS[$entity])) {
    adminJson(400, ['detail' => 'El tipo de registro no es válido.']);
}
// Cambiar la contraseña de otra cuenta, con el código que le llega a esa persona.
const ADMIN_PASSWORD_FIELDS = [
    'password_code' => [],
    'password_verify' => ['code'],
    'password_reset' => ['code', 'password'],
];
$passwordAction = $entity === 'users' && is_string($action) && isset(ADMIN_PASSWORD_FIELDS[$action]);
if (!$passwordAction && !in_array($action, ['create', 'update', 'deactivate', 'reactivate', 'delete'], true)) {
    adminJson(400, ['detail' => 'La acción no es válida.']);
}

$id = null;
if ($action !== 'create') {
    $id = $payload['id'] ?? null;
    if (!is_int($id) || $id < 1) {
        adminJson(400, ['detail' => 'El registro seleccionado no es válido.']);
    }
}

$data = [];
if ($passwordAction) {
    $input = is_array($payload['data'] ?? null) ? $payload['data'] : [];
    foreach (ADMIN_PASSWORD_FIELDS[$action] as $field) {
        $value = $input[$field] ?? null;
        if (!is_string($value) || $value === '' || strlen($value) > 256) {
            adminJson(422, ['detail' => $field === 'code' ? 'Escribe el código de 6 dígitos.' : 'Escribe la contraseña nueva.']);
        }
        $data[$field] = $value;
    }
}
if (in_array($action, ['create', 'update'], true)) {
    $input = $payload['data'] ?? [];
    if (!is_array($input)) {
        adminJson(400, ['detail' => 'Los datos enviados no son válidos.']);
    }
    foreach (ADMIN_FIELDS[$entity] as $field => $type) {
        if (!array_key_exists($field, $input)) {
            continue;
        }
        $value = $input[$field];
        if ($type === 'string') {
            $valid = is_string($value) && strlen($value) <= 2000;
        } elseif ($type === 'nullable_string') {
            $valid = $value === null || (is_string($value) && strlen($value) <= 2000);
        } elseif ($type === 'bool') {
            $valid = is_bool($value);
        } else {
            // Lista de ids enteros positivos.
            $valid = is_array($value) && count($value) <= 2000 && array_values($value) === $value
                && count(array_filter($value, static function ($item): bool {
                    return is_int($item) && $item > 0;
                })) === count($value);
        }
        if (!$valid) {
            adminJson(422, ['detail' => 'El campo ' . $field . ' no es válido.']);
        }
        $data[$field] = $value;
    }
}

$path = $entity . ($id !== null ? '/' . $id : '');
// [método, ruta] de cada acción. Desactivar es el primer paso; reactivar y
// eliminar para siempre trabajan sobre lo ya desactivado.
$rutas = [
    'create' => ['POST', $entity],
    'update' => ['PATCH', $path],
    'deactivate' => ['DELETE', $path],
    'reactivate' => ['POST', $path . '/reactivate'],
    'delete' => ['DELETE', $path . '/permanent'],
    'password_code' => ['POST', $path . '/password/code'],
    'password_verify' => ['POST', $path . '/password/verify'],
    'password_reset' => ['POST', $path . '/password/reset'],
];
[$metodo, $endpoint] = $rutas[$action];
adminForward(llamarBackend($metodo, $endpoint, $data));
