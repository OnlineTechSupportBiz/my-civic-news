<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Per-session CSRF token for mutating admin posts. */
final class Csrf
{
    public static function token(): string
    {
        if (empty($_SESSION['csrf'])) {
            $_SESSION['csrf'] = bin2hex(random_bytes(24));
        }
        return $_SESSION['csrf'];
    }

    public static function field(): string
    {
        return '<input type="hidden" name="csrf" value="' . self::token() . '">';
    }

    /** Non-fatal check for public forms: the caller keeps its own notice. */
    public static function valid(): bool
    {
        $sent = (string) ($_POST['csrf'] ?? '');
        return $sent !== '' && hash_equals((string) ($_SESSION['csrf'] ?? ''), $sent);
    }

    public static function check(): void
    {
        $sent = (string) ($_POST['csrf'] ?? '');
        if ($sent === '' || !hash_equals((string) ($_SESSION['csrf'] ?? ''), $sent)) {
            http_response_code(419);
            View::page('admin-denied', ['title' => 'Form expired', 'robots' => 'noindex'], [
                'user' => Auth::user(),
                'reason' => 'That form went stale. Reload the page and try again.',
            ]);
            exit;
        }
    }
}
