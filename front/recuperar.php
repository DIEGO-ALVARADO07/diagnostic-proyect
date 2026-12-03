<?php
// Cambiar la contraseña con un código enviado al correo registrado.
//
// Se llega desde el login ("¿Olvidaste tu contraseña?") o desde Mi perfil
// ("Cambiar contraseña"). Tres pasos, guardados en la sesión del servidor:
//   1. correo  → la API envía un código (POST /auth/password/code);
//   2. código  → la API lo confirma sin gastarlo (POST /auth/password/verify);
//   3. contraseña nueva → la API la cambia y cierra todas las sesiones
//      (POST /auth/password/reset). Después se vuelve a iniciar sesión.
// Nadie cambia su contraseña desde la aplicación sin este código.
require_once 'api_client.php';

function h($value): string {
    return htmlspecialchars((string) $value, ENT_QUOTES, 'UTF-8');
}

/** "laura@institucion.edu" → "l***@institucion.edu" (para no mostrar el correo completo). */
function correoOculto(string $correo): string {
    $partes = explode('@', $correo, 2);
    return count($partes) === 2 ? mb_substr($partes[0], 0, 1) . '***@' . $partes[1] : '***';
}

function mensajeApi(array $respuesta, string $alternativo): string {
    if (!empty($respuesta['error'])) {
        return 'No fue posible comunicarse con la API. Inténtalo de nuevo.';
    }
    $detalle = $respuesta['data']['detail'] ?? null;
    if (is_string($detalle) && $detalle !== '') {
        return $detalle;
    }
    if (is_array($detalle)) {
        // Errores de validación de FastAPI: se muestra uno sencillo.
        return 'Revisa los datos: el código son 6 dígitos y la contraseña, al menos 12 caracteres.';
    }
    return $alternativo;
}

if (empty($_SESSION['csrf_token'])) {
    $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
}
$estado = $_SESSION['password_change'] ?? ['step' => 'email'];
$error = '';
$correoEscrito = null;
$aviso = $_SESSION['password_change_notice'] ?? '';
unset($_SESSION['password_change_notice']);

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    $csrf = $_POST['csrf_token'] ?? '';
    $accion = $_POST['action'] ?? '';
    if (!is_string($csrf) || !hash_equals($_SESSION['csrf_token'], $csrf)) {
        $error = 'La página venció. Inténtalo de nuevo.';
    } elseif ($accion === 'start_over') {
        unset($_SESSION['password_change']);
        header('Location: recuperar.php');
        exit;
    } elseif ($accion === 'send_code') {
        $correo = trim((string) ($_POST['email'] ?? ($estado['email'] ?? '')));
        $correoEscrito = $correo;  // Si se rechaza, se deja escrito para corregirlo.
        if ($correo === '' || !filter_var($correo, FILTER_VALIDATE_EMAIL)) {
            $error = 'Escribe un correo electrónico válido.';
        } else {
            $respuesta = llamarBackend('POST', 'auth/password/code', ['email' => $correo], false);
            if ($respuesta['status'] === 202) {
                $_SESSION['password_change'] = ['step' => 'code', 'email' => $correo];
                $_SESSION['password_change_notice'] = (string) ($respuesta['data']['message'] ?? 'Te enviamos un código.');
                header('Location: recuperar.php');
                exit;
            }
            $error = mensajeApi($respuesta, 'No fue posible enviar el código.');
        }
    } elseif ($accion === 'verify_code' && ($estado['step'] ?? '') === 'code') {
        $codigo = preg_replace('/\D/', '', (string) ($_POST['code'] ?? ''));
        $respuesta = llamarBackend('POST', 'auth/password/verify', ['email' => $estado['email'], 'code' => $codigo], false);
        if ($respuesta['status'] === 200) {
            $_SESSION['password_change'] = ['step' => 'password', 'email' => $estado['email'], 'code' => $codigo];
            header('Location: recuperar.php');
            exit;
        }
        $error = mensajeApi($respuesta, 'El código no es válido.');
    } elseif ($accion === 'set_password' && ($estado['step'] ?? '') === 'password') {
        $nueva = (string) ($_POST['password'] ?? '');
        $confirmacion = (string) ($_POST['password_confirm'] ?? '');
        if (strlen($nueva) < 12) {
            $error = 'La contraseña debe tener al menos 12 caracteres.';
        } elseif ($nueva !== $confirmacion) {
            $error = 'Las dos contraseñas no coinciden.';
        } else {
            $respuesta = llamarBackend('POST', 'auth/password/reset', [
                'email' => $estado['email'], 'code' => $estado['code'], 'password' => $nueva,
            ], false);
            if ($respuesta['status'] === 204) {
                // La API cerró todas las sesiones de la cuenta: se vuelve a entrar.
                $_SESSION = [];
                session_regenerate_id(true);
                $_SESSION['login_notice'] = 'Tu contraseña se cambió. Inicia sesión con la nueva.';
                header('Location: login.php');
                exit;
            }
            if ($respuesta['status'] === 422 && is_string($respuesta['data']['detail'] ?? null)) {
                // El código venció o se gastó mientras tanto: hay que pedir otro.
                $_SESSION['password_change'] = ['step' => 'email', 'email' => $estado['email']];
            }
            $error = mensajeApi($respuesta, 'No se pudo cambiar la contraseña.');
        }
    }
    $estado = $_SESSION['password_change'] ?? ['step' => 'email'];
}

$paso = $estado['step'] ?? 'email';
$csrfToken = $_SESSION['csrf_token'];
$volver = !empty($_SESSION['token']) ? 'index.php?view=profile' : 'login.php';
?>
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Cambiar contraseña</title>
</head>
<body style="font-family: sans-serif; max-width: 420px; margin: 60px auto; padding: 0 16px;">
    <h2>Cambiar contraseña</h2>

    <?php if ($aviso): ?>
        <p style="color: #1f6b48;"><?= h($aviso) ?></p>
    <?php endif; ?>
    <?php if ($error): ?>
        <p style="color: #b3261e;"><?= h($error) ?></p>
    <?php endif; ?>

    <?php if ($paso === 'email'): ?>
        <p>Escribe el correo registrado en tu cuenta. Te enviaremos un código de 6 dígitos para cambiar la contraseña.</p>
        <form method="post" action="recuperar.php">
            <input type="hidden" name="csrf_token" value="<?= h($csrfToken) ?>">
            <input type="hidden" name="action" value="send_code">
            <div style="margin-bottom: 15px;">
                <label>Correo electrónico:</label><br>
                <input type="email" name="email" required maxlength="255" value="<?= h($correoEscrito ?? ($estado['email'] ?? '')) ?>" style="width: 100%; padding: 8px;" autocomplete="email">
            </div>
            <button type="submit" style="padding: 10px 20px;">Enviar código</button>
        </form>
    <?php elseif ($paso === 'code'): ?>
        <p>Escribe el código que enviamos a <strong><?= h(correoOculto($estado['email'])) ?></strong>. Vence en 15 minutos.</p>
        <form method="post" action="recuperar.php">
            <input type="hidden" name="csrf_token" value="<?= h($csrfToken) ?>">
            <input type="hidden" name="action" value="verify_code">
            <div style="margin-bottom: 15px;">
                <label>Código:</label><br>
                <input type="text" name="code" required inputmode="numeric" pattern="\d{6}" maxlength="6" autocomplete="one-time-code" style="width: 100%; padding: 8px; letter-spacing: 4px;">
            </div>
            <button type="submit" style="padding: 10px 20px;">Confirmar código</button>
        </form>
        <form method="post" action="recuperar.php" style="margin-top: 12px;">
            <input type="hidden" name="csrf_token" value="<?= h($csrfToken) ?>">
            <input type="hidden" name="action" value="send_code">
            <button type="submit" style="background: none; border: 0; color: #1f5f86; cursor: pointer; padding: 0;">¿No llegó? Enviar otro código</button>
        </form>
    <?php else: ?>
        <p>Código correcto. Escribe tu contraseña nueva (al menos 12 caracteres). Al guardarla se cierran todas tus sesiones y vuelves a entrar con la nueva.</p>
        <form method="post" action="recuperar.php">
            <input type="hidden" name="csrf_token" value="<?= h($csrfToken) ?>">
            <input type="hidden" name="action" value="set_password">
            <div style="margin-bottom: 10px;">
                <label>Contraseña nueva:</label><br>
                <input type="password" name="password" required minlength="12" maxlength="256" autocomplete="new-password" style="width: 100%; padding: 8px;">
            </div>
            <div style="margin-bottom: 15px;">
                <label>Repite la contraseña:</label><br>
                <input type="password" name="password_confirm" required minlength="12" maxlength="256" autocomplete="new-password" style="width: 100%; padding: 8px;">
            </div>
            <button type="submit" style="padding: 10px 20px;">Guardar contraseña</button>
        </form>
    <?php endif; ?>

    <div style="margin-top: 24px; font-size: 14px;">
        <?php if ($paso !== 'email'): ?>
            <form method="post" action="recuperar.php" style="display: inline;">
                <input type="hidden" name="csrf_token" value="<?= h($csrfToken) ?>">
                <input type="hidden" name="action" value="start_over">
                <button type="submit" style="background: none; border: 0; color: #1f5f86; cursor: pointer; padding: 0;">Usar otro correo</button>
            </form>
            ·
        <?php endif; ?>
        <a href="<?= h($volver) ?>">Volver</a>
    </div>
</body>
</html>
