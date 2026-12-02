<?php
require_once 'api_client.php';
verificarAutenticacion();

function h($value): string {
    return htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8');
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

function redirigir(string $vista, array $parametros = []): void {
    header('Location: index.php?' . http_build_query(['view' => $vista] + $parametros));
    exit;
}

if (empty($_SESSION['csrf_token'])) {
    $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
}

$rolSesion = $_SESSION['user']['role'] ?? '';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $csrf = $_POST['csrf_token'] ?? '';
    if (!is_string($csrf) || !hash_equals($_SESSION['csrf_token'], $csrf)) {
        $_SESSION['flash'] = ['type' => 'error', 'message' => 'La sesión del formulario venció. Intenta de nuevo.'];
        redirigir('dashboard');
    }

    $accion = $_POST['action'] ?? '';
    if ($accion === 'update_profile') {
        $datos = [
            'full_name' => trim($_POST['full_name'] ?? ''),
            'email' => trim($_POST['email'] ?? ''),
        ];
        $password = $_POST['password'] ?? '';
        if ($password !== '') {
            $datos['password'] = $password;
        }

        $respuesta = llamarBackend('PATCH', 'users/me', $datos);
        if ($respuesta['status'] === 200) {
            $_SESSION['user'] = $respuesta['data'];
            $_SESSION['flash'] = ['type' => 'success', 'message' => 'Tu perfil se actualizó correctamente.'];
        } else {
            $_SESSION['flash'] = ['type' => 'error', 'message' => mensajeDeRespuesta($respuesta, 'No se pudo actualizar el perfil.')];
        }
        redirigir('profile');
    }

    if ($accion === 'delete_excel_import' && $rolSesion === 'superadmin') {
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

    if ($accion === 'restore_excel_import' && $rolSesion === 'superadmin') {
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
    if ($accion === 'upload_enrollment' && $rolSesion === 'superadmin') {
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

    if ($accion === 'upload_excel' && in_array($rolSesion, ['director_curriculo', 'superadmin'], true)) {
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
    redirigir('dashboard');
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
$etiquetasRol = [
    'superadmin' => 'Super administrador',
    'directivo' => 'Directivo',
    'director_curriculo' => 'Director de currículo',
    'decano' => 'Decano',
    'director_programa' => 'Director de programa',
    'estudiante' => 'Estudiante',
];
$etiquetaRol = $etiquetasRol[$rol] ?? 'Cuenta';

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
$menuManejoEstudiantil = [
    'group' => 'Manejo estudiantil',
    'icon' => '◎',
    'items' => [
        ['view' => 'ese', 'label' => 'ESE', 'icon' => '▥'],
        ['view' => 'corhuila', 'label' => 'CORHUILA', 'icon' => '◧'],
        ['view' => 'report', 'label' => 'Importar Excel', 'icon' => '↑'],
        ['view' => 'students', 'label' => 'Estudiantes', 'icon' => '♧'],
        ['view' => 'courses', 'label' => 'Cursos', 'icon' => '◫'],
    ],
];
$menuSuperadminEstudiantil = $menuManejoEstudiantil;
// Primero: sin los matriculados del periodo no se pueden trabajar los otros Excel.
array_unshift($menuSuperadminEstudiantil['items'], ['view' => 'enrollment', 'label' => 'Matriculados', 'icon' => '▦']);

$menuPorRol = [
    'superadmin' => [
        ['view' => 'dashboard', 'label' => 'Dashboard', 'icon' => '⌂'],
        $menuSuperadminEstudiantil,
        [
            'group' => 'Histórico',
            'icon' => '◷',
            'items' => [
                ['view' => 'imports', 'label' => 'Importaciones', 'icon' => '▤'],
                ['view' => 'courses_deleted', 'label' => 'Cursos eliminados', 'icon' => '⟲'],
            ],
        ],
        [
            'group' => 'Seguridad',
            'icon' => '◈',
            'items' => [
                ['view' => 'users', 'label' => 'Usuarios', 'icon' => '♙'],
                ['view' => 'create_user', 'label' => 'Crear cuenta', 'icon' => '＋'],
                ['view' => 'roles', 'label' => 'Roles', 'icon' => '◇'],
                ['view' => 'permissions', 'label' => 'Permisos', 'icon' => '✓'],
                ['view' => 'faculties', 'label' => 'Facultades', 'icon' => '▣'],
            ],
        ],
        ['view' => 'profile', 'label' => 'Mi perfil', 'icon' => '○'],
    ],
    'director_curriculo' => [
        ['view' => 'dashboard', 'label' => 'Dashboard', 'icon' => '⌂'],
        $menuManejoEstudiantil,
        ['view' => 'profile', 'label' => 'Mi perfil', 'icon' => '○'],
    ],
];
// Directivo, decano y director de programa: su menú llega con el paso 2
// (Programas, Estudiantes e Histórico). Mientras tanto solo ven su perfil.
$menuSoloPerfil = [
    ['view' => 'profile', 'label' => 'Mi perfil', 'icon' => '○'],
];

$menu = $menuPorRol[$rol] ?? $menuSoloPerfil;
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
$vistaSolicitada = $_GET['view'] ?? 'dashboard';
$vistaSolicitada = is_string($vistaSolicitada) ? $vistaSolicitada : 'dashboard';
if (!in_array($vistaSolicitada, $vistasPermitidas, true)) {
    if (isset($vistas[$vistaSolicitada])) {
        $_SESSION['flash'] = ['type' => 'error', 'message' => 'No tienes permiso para abrir esa sección.'];
    }
    $vistaSolicitada = $vistasPermitidas[0] ?? 'profile';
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
if ($vistaSolicitada === 'imports' && $rol === 'superadmin') {
    $respuestaImportaciones = llamarBackend('GET', 'excel/dashboard/admin/imports', ['limit' => 100]);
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
    <link rel="stylesheet" href="dashboard.css">
    <?php foreach ((array) $vistaActual['style'] as $estilo): ?>
        <link rel="stylesheet" href="partials/<?= h($estilo) ?>">
    <?php endforeach; ?>
    <script src="dashboard.js" defer></script>
    <?php if (!empty($vistaActual['script'])): ?>
        <script type="module" src="<?= h($vistaActual['script']) ?>"></script>
    <?php endif; ?>
</head>
<body>
<div class="app-shell">
    <aside class="sidebar">
        <a class="brand" href="index.php?view=dashboard" aria-label="Diagnóstico académico, inicio">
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
