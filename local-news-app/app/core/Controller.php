<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Base controller: rendering, request helpers, error and JSON responses. */
abstract class Controller
{
    protected function render(string $view, array $vars = [], array $meta = [], string $active = ''): void
    {
        View::page($view, $meta, $vars, $active);
    }

    protected function partial(string $view, array $vars = []): void
    {
        View::partial($view, $vars);
    }

    protected function isPost(): bool
    {
        return ($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST';
    }

    protected function post(string $key, string $default = ''): string
    {
        return trim((string) ($_POST[$key] ?? $default));
    }

    protected function query(string $key, string $default = ''): string
    {
        return trim((string) ($_GET[$key] ?? $default));
    }

    protected function redirect(string $to, int $code = 303): void
    {
        // Location is an open-redirect sink, so accept same-site paths only and fall back
        // to the home page rather than emitting a half-built target
        $safe = Security::safeRedirect($to);
        header('Location: ' . ($safe !== '' ? $safe : '/'), true, $code);
    }

    protected function json(array $data, int $code = 200): void
    {
        http_response_code($code);
        header('Content-Type: application/json; charset=utf-8');
        header('Cache-Control: no-store');
        echo json_encode($data, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT | JSON_UNESCAPED_SLASHES);
    }

    protected function notFound(): void
    {
        (new ErrorsController())->notFound();
    }
}
