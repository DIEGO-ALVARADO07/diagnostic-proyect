<?php
require_once 'api_client.php';
verificarAutenticacion();

function h($value): string {
    return htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8');
}

/**
 * Ruta con la fecha del archivo (`main.js?v=1764891970`): el navegador vuelve a
 * descargarlo apenas cambia, sin que nadie tenga que recargar con Ctrl + F5.
 */
function conVersion(string $ruta): string {
    $archivo = __DIR__ . '/' . $ruta;
    return is_file($archivo) ? $ruta . '?v=' . filemtime($archivo) : $ruta;
}

/**
 * Mapa de importación para los módulos JS de partials/: cada `import` de otro
 * módulo (por ejemplo `../../shared/js/api.js`) también pide la versión con la
 * fecha del archivo, así ningún módulo queda viejo en la caché.
 */
function mapaDeModulos(): string {
    $base = __DIR__ . '/partials';
    $imports = [];
    $archivos = new RecursiveIteratorIterator(new RecursiveDirectoryIterator($base, FilesystemIterator::SKIP_DOTS));
    foreach ($archivos as $archivo) {
        if ($archivo->getExtension() !== 'js') {
            continue;
        }
        $relativa = 'partials/' . str_replace(DIRECTORY_SEPARATOR, '/', substr($archivo->getPathname(), strlen($base) + 1));
        $imports['./' . $relativa] = './' . $relativa . '?v=' . $archivo->getMTime();
    }
    ksort($imports);
    return json_encode(['imports' => $imports], JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP);
}

function inicialDe(string $texto): string {
    $inicial = function_exists('mb_substr')
        ? mb_substr($texto, 0, 1, 'UTF-8')
        : substr($texto, 0, 1);
    return function_exists('mb_strtoupper')
        ? mb_strtoupper($inicial, 'UTF-8')
        : strtoupper($inicial);
}

function mensajeDeRespuesta(array $respuesta, string $alternativo): string {
    if (!empty($respuesta['error'])) {
        return 'No fue posible comunicarse con la API. Verifica que el servicio esté disponible.';
    }

    $detail = $respuesta['data']['detail'] ?? $respuesta['data']['message'] ?? null;
    if (is_string($detail) && $detail !== '') {
        return $detail;
    }
    if (is_array($detail) && !empty($detail['message']) && is_string($detail['message'])) {
        return $detail['message'];
    }

    return $alternativo;
}

/**
 * Periodos en los que se puede subir un archivo: el actual y el anterior.
 *
 * Ejemplo: en noviembre de 2026 → 2026-2 y 2026-1; en enero de 2027 → 2027-1
 * y 2026-2 (para subir tarde los resultados del semestre que acaba de cerrar).
 * Así no se puede subir por error a un periodo viejo (2024, 2025) ni a uno
 * que todavía no empieza.
 */
function periodosDeCarga(?DateTimeImmutable $hoy = null): array {
    $hoy = $hoy ?? new DateTimeImmutable('now');
    $anio = (int) $hoy->format('Y');
    if ((int) $hoy->format('n') <= 6) {
        return [$anio . '-1', ($anio - 1) . '-2'];
    }
    return [$anio . '-2', $anio . '-1'];
}

/** Sin vista (''), lleva a la pantalla de inicio de la cuenta (la primera de su menú). */
function redirigir(string $vista, array $parametros = []): void {
    $consulta = http_build_query(($vista === '' ? [] : ['view' => $vista]) + $parametros);
    header('Location: index.php' . ($consulta === '' ? '' : '?' . $consulta));
    exit;
}

if (empty($_SESSION['csrf_token'])) {
    $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
}

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $csrf = $_POST['csrf_token'] ?? '';
    if (!is_string($csrf) || !hash_equals($_SESSION['csrf_token'], $csrf)) {
        $_SESSION['flash'] = ['type' => 'error', 'message' => 'La sesión del formulario venció. Intenta de nuevo.'];
        redirigir('');
    }

    $accion = $_POST['action'] ?? '';
    if ($accion === 'update_profile') {
        // La contraseña no va aquí: se cambia con un código al correo (recuperar.php).
        $datos = [
            'full_name' => trim($_POST['full_name'] ?? ''),
            'email' => trim($_POST['email'] ?? ''),
        ];

        $respuesta = llamarBackend('PATCH', 'users/me', $datos);
        if ($respuesta['status'] === 200) {
            $_SESSION['user'] = $respuesta['data'];
            $_SESSION['flash'] = ['type' => 'success', 'message' => 'Tu perfil se actualizó correctamente.'];
        } else {
            $_SESSION['flash'] = ['type' => 'error', 'message' => mensajeDeRespuesta($respuesta, 'No se pudo actualizar el perfil.')];
        }
        redirigir('profile');
    }

    // Cambiar contraseña desde Mi perfil: se envía el código al correo registrado
    // y se sigue en recuperar.php (código y luego la contraseña nueva).
    if ($accion === 'request_password_code') {
        $correo = (string) ($_SESSION['user']['email'] ?? '');
        $respuesta = llamarBackend('POST', 'auth/password/code', ['email' => $correo], false);
        if ($correo !== '' && $respuesta['status'] === 202) {
            $_SESSION['password_change'] = ['step' => 'code', 'email' => $correo];
            $_SESSION['password_change_notice'] = (string) ($respuesta['data']['message'] ?? 'Te enviamos un código.');
            header('Location: recuperar.php');
            exit;
        }
        $_SESSION['flash'] = ['type' => 'error', 'message' => mensajeDeRespuesta($respuesta, 'No fue posible enviar el código.')];
        redirigir('profile');
    }

    if ($accion === 'delete_excel_import' && tienePermiso('manage_imports')) {
        $importId = $_POST['import_id'] ?? '';
        if (!is_string($importId) || preg_match('/^[a-f0-9-]{36}$/i', $importId) !== 1) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'La importación seleccionada no es válida.'];
        } else {
            $respuesta = llamarBackend(
                'DELETE',
                'excel/dashboard/imports/' . rawurlencode($importId)
            );
            if ($respuesta['status'] === 204) {
                $_SESSION['flash'] = ['type' => 'success', 'message' => 'La importación se desactivó y ya no aparece en las consultas de los usuarios. Su estado permanece en el historial administrativo.'];
            } else {
                $_SESSION['flash'] = ['type' => 'error', 'message' => mensajeDeRespuesta($respuesta, 'No se pudo eliminar la importación.')];
            }
        }
        redirigir('imports');
    }

    if ($accion === 'restore_excel_import' && esSuperadmin()) {
        $importId = $_POST['import_id'] ?? '';
        if (!is_string($importId) || preg_match('/^[a-f0-9-]{36}$/i', $importId) !== 1) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'La importación seleccionada no es válida.'];
        } else {
            $respuesta = llamarBackend(
                'POST',
                'excel/dashboard/imports/' . rawurlencode($importId) . '/restore'
            );
            if ($respuesta['status'] === 200) {
                $_SESSION['flash'] = ['type' => 'success', 'message' => (string) ($respuesta['data']['message'] ?? 'La importación se restauró.')];
            } else {
                $_SESSION['flash'] = ['type' => 'error', 'message' => mensajeDeRespuesta($respuesta, 'No se pudo restaurar la importación.')];
            }
        }
        redirigir('imports');
    }

    // Matriculados (fase 14a): el archivo oficial de estudiantes del periodo.
    // Solo el administrador lo sube; de él salen el programa y el semestre de CORHUILA.
    if ($accion === 'upload_enrollment' && tienePermiso('manage_enrollment')) {
        $uploadedFile = $_FILES['file'] ?? null;
        $periodo = $_POST['period'] ?? '';
        if (!is_string($periodo) || !in_array($periodo, periodosDeCarga(), true)) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'Solo se puede subir el archivo del periodo actual o del anterior (' . implode(' o ', periodosDeCarga()) . ').'];
        } elseif (!is_array($uploadedFile) || ($uploadedFile['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'Selecciona un archivo Excel válido para continuar.'];
        } elseif (($uploadedFile['size'] ?? 0) > 30 * 1024 * 1024) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'El archivo supera el límite permitido de 30 MB.'];
        } else {
            $respuesta = llamarBackendMultipart(
                'enrollment/import',
                ['period' => $periodo],
                [
                    'field' => 'file',
                    'tmp_name' => $uploadedFile['tmp_name'],
                    'type' => $uploadedFile['type'] ?? '',
                    'name' => $uploadedFile['name'] ?? '',
                ]
            );
            if ($respuesta['status'] === 201) {
                $carga = $respuesta['data'];
                $mensaje = 'Se cargaron ' . number_format((int) ($carga['students'] ?? 0), 0, ',', '.') . ' estudiantes matriculados en ' . $periodo
                    . ' (' . number_format((int) ($carga['rows'] ?? 0), 0, ',', '.') . ' filas; '
                    . (int) ($carga['double_program'] ?? 0) . ' en doble programa).';
                if (!empty($carga['replaced_previous'])) {
                    $mensaje .= ' Reemplazó al archivo anterior de ese periodo.';
                }
                if (!empty($carga['corhuila_rows_updated'])) {
                    $mensaje .= ' Se actualizaron ' . (int) $carga['corhuila_rows_updated'] . ' resultados de CORHUILA con su programa, documento y semestre.';
                }
                if (!empty($carga['rejected'])) {
                    $mensaje .= ' Se omitieron ' . (int) $carga['rejected'] . ' filas sin documento o sin programa.';
                }
                $_SESSION['flash'] = ['type' => 'success', 'message' => $mensaje];
            } else {
                $_SESSION['flash'] = ['type' => 'error', 'message' => mensajeDeRespuesta($respuesta, 'No se pudo cargar el archivo de matriculados.')];
            }
        }
        redirigir('enrollment', is_string($periodo) && preg_match('/^\d{4}-[12]$/', $periodo) === 1 ? ['period' => $periodo] : []);
    }

    if ($accion === 'upload_excel' && tienePermiso('upload_excel')) {
        $uploadedFile = $_FILES['file'] ?? null;
        $fuente = $_POST['source'] ?? '';
        $periodo = $_POST['period'] ?? '';
        if (!in_array($fuente, ['ESE', 'CORHUILA'], true) || !is_string($periodo) || preg_match('/^\d{4}-[12]$/', $periodo) !== 1) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'Elige la prueba (ESE o CORHUILA) y el periodo de la carga.'];
        } elseif (!in_array($periodo, periodosDeCarga(), true)) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'Solo se pueden subir archivos del periodo actual o del anterior (' . implode(' o ', periodosDeCarga()) . ').'];
        } elseif (!is_array($uploadedFile) || ($uploadedFile['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'Selecciona un archivo Excel válido para continuar.'];
        } elseif (($uploadedFile['size'] ?? 0) > 30 * 1024 * 1024) {
            $_SESSION['flash'] = ['type' => 'error', 'message' => 'El archivo supera el límite permitido de 30 MB.'];
        } else {
            $respuesta = llamarBackendMultipart(
                'excel/dashboard/import',
                ['source' => $fuente, 'period' => $periodo],
                [
                    'field' => 'file',
                    'tmp_name' => $uploadedFile['tmp_name'],
                    'type' => $uploadedFile['type'] ?? '',
                    'name' => $uploadedFile['name'] ?? '',
                ]
            );
            if ($respuesta['status'] === 200) {
                $importacion = $respuesta['data'];
                if (($importacion['status'] ?? '') === 'ACTIVE') {
                    $_SESSION['flash'] = [
                        'type' => 'success',
                        'message' => 'El archivo de ' . $fuente . ' (' . $periodo . ') se importó y sus resultados ya están disponibles en el dashboard.',
                    ];
                } else {
                    $_SESSION['flash'] = [
                        'type' => 'success',
                        'message' => 'Este archivo ya existe como una importación histórica. No se activó de nuevo; el dashboard conserva la versión activa actual.',
                    ];
                }
            } else {
                $_SESSION['flash'] = ['type' => 'error', 'message' => mensajeDeRespuesta($respuesta, 'No se pudo importar el archivo Excel.')];
            }
        }
        redirigir('dashboard');
    }

    $_SESSION['flash'] = ['type' => 'error', 'message' => 'No tienes permiso para realizar esa acción.'];
    redirigir('');
}

$respuestaPerfil = llamarBackend('GET', 'users/me');
$errorCarga = null;
$usuario = $_SESSION['user'] ?? [];
if ($respuestaPerfil['status'] === 200 && is_array($respuestaPerfil['data'])) {
    $usuario = $respuestaPerfil['data'];
    $_SESSION['user'] = $usuario;
} else {
    $errorCarga = mensajeDeRespuesta($respuestaPerfil, 'No fue posible cargar tu perfil.');
}

$rol = $usuario['role'] ?? '';
// El nombre del rol viene de la API: así también se ven bien los roles propios.
$etiquetaRol = is_string($usuario['role_name'] ?? null) && $usuario['role_name'] !== ''
    ? $usuario['role_name']
    : 'Cuenta';

$vistas = [
    'enrollment' => [
        'title' => 'Matriculados',
        'screen' => 'enrollment/screen.php',
        'style' => ['shared/style.css', 'students/style.css', 'report/style.css', 'enrollment/style.css'],
        'script' => 'partials/enrollment/js/main.js',
    ],
    'dashboard' => [
        'title' => 'Dashboard',
        'screen' => 'dashboard/screen.php',
        'style' => ['shared/style.css', 'dashboard/style.css'],
        'script' => 'partials/dashboard/js/main.js',
    ],
    'participation' => [
        'title' => 'Participación por programa',
        'screen' => 'participation/screen.php',
        'style' => ['shared/style.css', 'programs/style.css', 'participation/style.css'],
        'script' => 'partials/participation/js/main.js',
    ],
    'programs' => [
        'title' => 'Progreso por programa',
        'screen' => 'programs/screen.php',
        'style' => ['shared/style.css', 'programs/style.css'],
        'script' => 'partials/programs/js/main.js',
    ],
    'system_usage' => [
        'title' => 'Consumo de servicios',
        'screen' => 'system/usage.php',
        'style' => ['shared/style.css', 'system/style.css'],
        'script' => 'partials/system/js/usage.js',
    ],
    'system_status' => [
        'title' => 'Estado del sistema',
        'screen' => 'system/status.php',
        'style' => ['shared/style.css', 'system/style.css'],
        'script' => 'partials/system/js/status.js',
    ],
    'system_audit' => [
        'title' => 'Auditoría',
        'screen' => 'system/audit.php',
        'style' => ['shared/style.css', 'system/style.css'],
        'script' => 'partials/system/js/audit.js',
    ],
    'student_trace' => [
        'title' => 'Por estudiante',
        'screen' => 'student_trace/screen.php',
        'style' => ['shared/style.css', 'programs/style.css', 'student_trace/style.css'],
        'script' => 'partials/student_trace/js/main.js',
    ],
    'ese' => [
        'title' => 'ESE',
        'screen' => 'ese/screen.php',
        'style' => 'shared/style.css',
        'script' => 'partials/ese/js/main.js',
    ],
    'corhuila' => [
        'title' => 'CORHUILA',
        'screen' => 'corhuila/screen.php',
        'style' => ['shared/style.css', 'students/style.css', 'corhuila/style.css'],
        'script' => 'partials/corhuila/js/main.js',
    ],
    // Seguridad (solo superadmin): pantallas en JS sobre partials/shared/admin.php.
    'users' => [
        'title' => 'Usuarios',
        'screen' => 'users/screen.php',
        'style' => 'shared/admin.css',
        'script' => 'partials/users/js/main.js',
    ],
    'create_user' => [
        'title' => 'Crear cuenta',
        'screen' => 'create_user/screen.php',
        'style' => ['shared/admin.css', 'create_user/style.css'],
        'script' => 'partials/create_user/js/main.js',
    ],
    'roles' => [
        'title' => 'Roles',
        'screen' => 'roles/screen.php',
        'style' => 'shared/admin.css',
        'script' => 'partials/roles/js/main.js',
    ],
    'permissions' => [
        'title' => 'Permisos',
        'screen' => 'permissions/screen.php',
        'style' => 'shared/admin.css',
        'script' => 'partials/permissions/js/main.js',
    ],
    'faculties' => [
        'title' => 'Facultades',
        'screen' => 'faculties/screen.php',
        'style' => 'shared/admin.css',
        'script' => 'partials/faculties/js/main.js',
    ],
    'students' => [
        'title' => 'Estudiantes',
        'screen' => 'students/screen.php',
        'style' => ['shared/style.css', 'students/style.css'],
        'script' => 'partials/students/js/main.js',
    ],
    'courses' => [
        'title' => 'Cursos',
        'screen' => 'courses/screen.php',
        'style' => ['shared/style.css', 'students/style.css', 'courses/style.css'],
        'script' => 'partials/courses/js/main.js',
    ],
    'courses_deleted' => [
        'title' => 'Cursos eliminados',
        'screen' => 'courses_deleted/screen.php',
        'style' => ['shared/style.css', 'students/style.css', 'courses/style.css', 'courses_deleted/style.css'],
        'script' => 'partials/courses_deleted/js/main.js',
    ],
    'report' => [
        'title' => 'Importar Excel',
        'screen' => 'report/screen.php',
        'style' => 'report/style.css',
    ],
    'profile' => [
        'title' => 'Mi perfil',
        'screen' => 'profile/screen.php',
        'style' => 'profile/style.css',
    ],
    'imports' => [
        'title' => 'Importaciones',
        'screen' => 'imports/screen.php',
        'style' => 'imports/style.css',
    ],
];

// El menú se arma por módulos que se despliegan, para no ocupar toda la barra
// lateral. Un elemento con 'group' es un módulo; uno con 'view', un enlace.
// Cada enlace dice qué permiso pide ('permission': basta con uno de la lista)
// o si es solo del superadmin ('superadmin'). Así un rol nuevo, creado desde
// Seguridad → Roles, ve lo que sus permisos le abren. Un módulo sin enlaces
// visibles no aparece. Mi perfil lo ven todos.
$menuCompleto = [
    ['view' => 'dashboard', 'label' => 'Dashboard', 'icon' => '⌂', 'permission' => 'view_results'],
    // Reporte general: participación por programa en ESE y CORHUILA, en una
    // sola gráfica. El decano y el director de programa la ven con sus programas.
    ['view' => 'participation', 'label' => 'Participación', 'icon' => '▤', 'permission' => 'view_participation'],
    [
        'group' => 'Manejo estudiantil',
        'icon' => '◎',
        'items' => [
            // Primero: sin los matriculados del periodo no se pueden trabajar los otros Excel.
            ['view' => 'enrollment', 'label' => 'Matriculados', 'icon' => '▦', 'permission' => 'manage_enrollment'],
            ['view' => 'ese', 'label' => 'ESE', 'icon' => '▥', 'permission' => 'view_results'],
            ['view' => 'corhuila', 'label' => 'CORHUILA', 'icon' => '◧', 'permission' => 'view_results'],
            ['view' => 'report', 'label' => 'Importar Excel', 'icon' => '↑', 'permission' => 'upload_excel'],
            ['view' => 'students', 'label' => 'Estudiantes', 'icon' => '♧', 'permission' => 'view_students'],
            ['view' => 'courses', 'label' => 'Cursos', 'icon' => '◫', 'permission' => 'view_courses'],
        ],
    ],
    [
        // Trazabilidad M1 → M2 → CORHUILA → M3. El decano y el director de
        // programa la ven con solo sus programas (la API aplica el alcance).
        'group' => 'Trazabilidad',
        'icon' => '⇢',
        'items' => [
            ['view' => 'programs', 'label' => 'Progreso por programa', 'icon' => '▧', 'permission' => 'view_programs'],
            ['view' => 'student_trace', 'label' => 'Por estudiante', 'icon' => '◉', 'permission' => 'view_programs'],
        ],
    ],
    [
        'group' => 'Histórico',
        'icon' => '◷',
        'items' => [
            ['view' => 'imports', 'label' => 'Importaciones', 'icon' => '▤', 'permission' => ['view_history', 'manage_imports']],
            ['view' => 'courses_deleted', 'label' => 'Cursos eliminados', 'icon' => '⟲', 'superadmin' => true],
        ],
    ],
    [
        // Las pantallas de Seguridad usan partials/shared/admin.php, que es solo del superadmin.
        'group' => 'Seguridad',
        'icon' => '◈',
        'items' => [
            ['view' => 'users', 'label' => 'Usuarios', 'icon' => '♙', 'superadmin' => true],
            ['view' => 'create_user', 'label' => 'Crear cuenta', 'icon' => '＋', 'superadmin' => true],
            ['view' => 'roles', 'label' => 'Roles', 'icon' => '◇', 'superadmin' => true],
            ['view' => 'permissions', 'label' => 'Permisos', 'icon' => '✓', 'superadmin' => true],
            ['view' => 'faculties', 'label' => 'Facultades', 'icon' => '▣', 'superadmin' => true],
        ],
    ],
    [
        // Módulos técnicos (roles, paso 5): view_system y view_audit (el superadmin).
        'group' => 'Sistema',
        'icon' => '◎',
        'items' => [
            ['view' => 'system_usage', 'label' => 'Consumo de servicios', 'icon' => '▦', 'permission' => ['view_system']],
            ['view' => 'system_status', 'label' => 'Estado del sistema', 'icon' => '◉', 'permission' => ['view_system']],
            ['view' => 'system_audit', 'label' => 'Auditoría', 'icon' => '≣', 'permission' => ['view_audit']],
        ],
    ],
    ['view' => 'profile', 'label' => 'Mi perfil', 'icon' => '○'],
];

/** ¿La cuenta puede abrir este enlace del menú? */
function enlaceVisible(array $enlace): bool {
    if (!empty($enlace['superadmin'])) {
        return esSuperadmin();
    }
    return !isset($enlace['permission']) || tienePermiso($enlace['permission']);
}

/** El menú con solo lo que la cuenta puede abrir; los módulos vacíos se quitan. */
function menuDeLaCuenta(array $menu): array {
    $visible = [];
    foreach ($menu as $item) {
        if (isset($item['group'])) {
            $item['items'] = array_values(array_filter($item['items'], 'enlaceVisible'));
            if ($item['items']) {
                $visible[] = $item;
            }
        } elseif (enlaceVisible($item)) {
            $visible[] = $item;
        }
    }
    return $visible;
}

$menu = menuDeLaCuenta($menuCompleto);
/** Las vistas del menú, incluidas las de cada módulo, en orden. */
function vistasDelMenu(array $menu): array {
    $vistasMenu = [];
    foreach ($menu as $item) {
        foreach ($item['items'] ?? [$item] as $enlace) {
            $vistasMenu[] = $enlace['view'];
        }
    }
    return $vistasMenu;
}
$vistasPermitidas = vistasDelMenu($menu);
// Pantalla de inicio (sin vista en la URL): el Dashboard; si no lo tiene,
// Progreso por programa (decano y director de programa); si tampoco, la
// primera del menú.
$vistaInicio = $vistasPermitidas[0] ?? 'profile';
// Sin Dashboard (decano y director de programa), Participación: la métrica más fácil de leer.
foreach (['dashboard', 'participation', 'programs'] as $preferida) {
    if (in_array($preferida, $vistasPermitidas, true)) {
        $vistaInicio = $preferida;
        break;
    }
}
$vistaSolicitada = $_GET['view'] ?? $vistaInicio;
$vistaSolicitada = is_string($vistaSolicitada) ? $vistaSolicitada : $vistaInicio;
if (!in_array($vistaSolicitada, $vistasPermitidas, true)) {
    if (isset($vistas[$vistaSolicitada])) {
        $_SESSION['flash'] = ['type' => 'error', 'message' => 'No tienes permiso para abrir esa sección.'];
    }
    $vistaSolicitada = $vistaInicio;
}

$vistaActual = $vistas[$vistaSolicitada];
$rutaPantalla = __DIR__ . '/partials/' . $vistaActual['screen'];
$usuarioNombre = $usuario['full_name'] ?? $usuario['username'] ?? 'Usuario';
$usuarioInicial = inicialDe((string) $usuarioNombre);
$csrfToken = $_SESSION['csrf_token'];

$flash = $_SESSION['flash'] ?? null;
unset($_SESSION['flash']);

$importaciones = [];
$errorImportaciones = null;
// Quien gestiona importaciones ve también las desactivadas y puede desactivar;
// los demás (directivo, director de currículo) solo consultan las vigentes.
$gestionaImportaciones = tienePermiso('manage_imports');
if ($vistaSolicitada === 'imports') {
    $respuestaImportaciones = $gestionaImportaciones
        ? llamarBackend('GET', 'excel/dashboard/admin/imports', ['limit' => 100])
        : llamarBackend('GET', 'excel/dashboard/imports', ['limit' => 100]);
    if (
        $respuestaImportaciones['status'] === 200
        && is_array($respuestaImportaciones['data']['imports'] ?? null)
    ) {
        $importaciones = $respuestaImportaciones['data']['imports'];
    } else {
        $errorImportaciones = mensajeDeRespuesta(
            $respuestaImportaciones,
            'No se pudo cargar el historial de importaciones.'
        );
    }
}

?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><?= h($vistaActual['title']) ?> | Diagnóstico académico</title>
    <link rel="stylesheet" href="<?= h(conVersion('dashboard.css')) ?>">
    <?php foreach ((array) $vistaActual['style'] as $estilo): ?>
        <link rel="stylesheet" href="<?= h(conVersion('partials/' . $estilo)) ?>">
    <?php endforeach; ?>
    <script src="<?= h(conVersion('dashboard.js')) ?>" defer></script>
    <?php if (!empty($vistaActual['script'])): ?>
        <!-- Antes de cualquier módulo: las versiones de los que se importan. -->
        <script type="importmap"><?= mapaDeModulos() ?></script>
        <script type="module" src="<?= h(conVersion($vistaActual['script'])) ?>"></script>
    <?php endif; ?>
</head>
<body data-permissions="<?= h(implode(' ', esSuperadmin() ? ['superadmin'] : permisosDeSesion())) ?>">
<div class="app-shell">
    <aside class="sidebar">
        <a class="brand" href="index.php" aria-label="Diagnóstico académico, inicio">
            <span class="brand-mark">D</span>
            <span><strong>Diagnóstico</strong><small>Panel académico</small></span>
        </a>

        <div class="sidebar-label">MENÚ PRINCIPAL</div>
        <nav class="side-nav" aria-label="Navegación principal">
            <?php foreach ($menu as $item): ?>
                <?php if (isset($item['group'])): ?>
                    <?php $grupoActivo = in_array($vistaSolicitada, vistasDelMenu($item['items']), true); ?>
                    <details class="nav-group<?= $grupoActivo ? ' has-active' : '' ?>"<?= $grupoActivo ? ' open' : '' ?>>
                        <summary class="nav-link nav-group-toggle">
                            <span class="nav-icon"><?= h($item['icon']) ?></span><span class="nav-group-label"><?= h($item['group']) ?></span><span class="nav-caret" aria-hidden="true">›</span>
                        </summary>
                        <div class="nav-group-items">
                            <?php foreach ($item['items'] as $enlace): ?>
                                <a class="nav-link nav-sublink<?= $vistaSolicitada === $enlace['view'] ? ' active' : '' ?>" href="index.php?view=<?= h($enlace['view']) ?>"<?= $vistaSolicitada === $enlace['view'] ? ' aria-current="page"' : '' ?>>
                                    <span class="nav-icon"><?= h($enlace['icon']) ?></span><?= h($enlace['label']) ?>
                                </a>
                            <?php endforeach; ?>
                        </div>
                    </details>
                <?php else: ?>
                    <a class="nav-link<?= $vistaSolicitada === $item['view'] ? ' active' : '' ?>" href="index.php?view=<?= h($item['view']) ?>"<?= $vistaSolicitada === $item['view'] ? ' aria-current="page"' : '' ?>>
                        <span class="nav-icon"><?= h($item['icon']) ?></span><?= h($item['label']) ?>
                    </a>
                <?php endif; ?>
            <?php endforeach; ?>
        </nav>

        <div class="sidebar-bottom">
            <div class="account-card">
                <div class="account-avatar"><?= h($usuarioInicial) ?></div>
                <div><strong><?= h($usuarioNombre) ?></strong><small><?= h($etiquetaRol) ?></small></div>
            </div>
            <a class="logout-link" href="logout.php"><span>↪</span>Cerrar sesión</a>
        </div>
    </aside>

    <main class="main-content">
        <header class="topbar">
            <div class="mobile-brand">
                <button type="button" class="mobile-menu-toggle" data-menu-toggle aria-label="Abrir menú">☰</button>
                <span class="brand-mark">D</span><strong>Diagnóstico</strong>
            </div>
            <div class="breadcrumb">Espacio de trabajo <span>/</span> <strong><?= h($vistaActual['title']) ?></strong></div>
            <div class="topbar-user">
                <div class="avatar"><?= h($usuarioInicial) ?></div>
                <div class="topbar-user-copy"><strong><?= h($usuarioNombre) ?></strong><span><?= h($etiquetaRol) ?></span></div>
            </div>
        </header>

        <div class="page-content">
            <?php if ($flash): ?>
                <div class="notice notice-<?= h($flash['type'] ?? 'error') ?>" role="status"><?= h($flash['message'] ?? '') ?></div>
            <?php endif; ?>
            <?php if ($errorCarga): ?>
                <div class="notice notice-error" role="alert"><?= h($errorCarga) ?></div>
            <?php endif; ?>

            <?php require $rutaPantalla; ?>

            <footer class="page-footer"><span>Diagnóstico académico</span><span>Gestión de perfiles y lectura de reportes</span></footer>
        </div>
    </main>
</div>
</body>
</html>
