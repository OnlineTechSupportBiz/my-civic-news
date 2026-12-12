<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
// dev-only router for `php -S`: serve real files, hand everything else to the front controller.
// Lives outside the document root so nothing dev-only ships.
$root = realpath(__DIR__ . '/public_html') ?: __DIR__ . '/public_html';
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
// realpath() resolves ../ and symlinks, so a crafted path cannot pull a file from
// outside the document root by asking for it
$file = realpath($root . $path);
if ($path !== '/' && $file !== false && str_starts_with($file, $root) && is_file($file)) {
    return false;
}
require $root . '/index.php';
