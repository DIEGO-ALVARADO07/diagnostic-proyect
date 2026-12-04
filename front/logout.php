<?php
require_once 'api_client.php';

// Cierra también la sesión en la API: el token deja de servir de inmediato y
// la auditoría anota "Cerró sesión". Si la API no responde, igual se sale.
if (!empty($_SESSION['token'])) {
    llamarBackend('POST', 'auth/logout');
}
forzarLogout();
