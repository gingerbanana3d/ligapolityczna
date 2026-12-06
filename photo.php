<?php
// Pośredniczy w pobieraniu zdjęcia posła z API Sejmu i trzyma je w cache.
require __DIR__ . '/config.php';
$id = (int)($_GET['id'] ?? 0);
if ($id < 1 || $id > 999) { http_response_code(404); exit; }
$file = CACHE_DIR . "/photo_$id.jpg";
if (!is_file($file) || time() - filemtime($file) > 30 * 86400) {
    $img = FIXTURES ? null : @file_get_contents(API . "/MP/$id/photo-mini");
    if ($img) file_put_contents($file, $img, LOCK_EX);
}
if (is_file($file)) {
    header('Content-Type: image/jpeg');
    header('Cache-Control: public, max-age=604800');
    readfile($file);
} else {
    header('Content-Type: image/svg+xml');
    echo '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 56 70"><rect width="56" height="70" fill="#e7e3dd"/><circle cx="28" cy="26" r="11" fill="#c9c2b8"/><path d="M8 70c2-16 11-24 20-24s18 8 20 24z" fill="#c9c2b8"/></svg>';
}
