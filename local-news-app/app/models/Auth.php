<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

final class Auth
{
    public static function user(): ?array
    {
        $id = $_SESSION['user_id'] ?? null;
        if (!$id) {
            return null;
        }
        $st = Db::pdo()->prepare('SELECT id,email,name,is_admin,created_at,timezone FROM users WHERE id=?');
        $st->execute([$id]);
        return $st->fetch() ?: null;
    }

    public static function isAdmin(): bool
    {
        $u = self::user();
        return $u !== null && (int) $u['is_admin'] === 1;
    }

    /** Gate a page behind an admin session. */
    public static function requireAdmin(): array
    {
        $u = self::user();
        if ($u === null) {
            header('Location: /login?next=' . urlencode($_SERVER['REQUEST_URI'] ?? '/admin'), true, 303);
            exit;
        }
        if ((int) $u['is_admin'] !== 1) {
            http_response_code(403);
            View::page('admin-denied', ['title' => 'Admins only', 'robots' => 'noindex'], ['user' => $u]);
            exit;
        }
        return $u;
    }

    /** First account on a fresh install is the owner. */
    public static function isFirstUser(): bool
    {
        return (int) Db::pdo()->query('SELECT COUNT(*) FROM users')->fetchColumn() === 0;
    }

    public static function createToken(int $userId, string $purpose, int $ttlMin): string
    {
        $raw = bin2hex(random_bytes(32));
        // expiry is computed by the database in UTC, so a host whose php.ini says
        // America/Chicago cannot write a token that is already expired
        $st = Db::pdo()->prepare(
            'INSERT INTO login_tokens (token_hash,user_id,purpose,expires_at)
             VALUES (?,?,?, DATE_ADD(UTC_TIMESTAMP(), INTERVAL ? MINUTE))'
        );
        $st->execute([hash('sha256', $raw), $userId, $purpose, max(1, $ttlMin)]);
        return $raw;
    }

    public static function consumeToken(string $raw, string $purpose): ?array
    {
        $hash = hash('sha256', $raw);
        $pdo = Db::pdo();
        $st = $pdo->prepare('SELECT token_hash,user_id FROM login_tokens WHERE token_hash=? AND purpose=? AND used_at IS NULL AND expires_at > UTC_TIMESTAMP()');
        $st->execute([$hash, $purpose]);
        $row = $st->fetch();
        if (!$row) {
            return null;
        }
        $pdo->prepare('UPDATE login_tokens SET used_at=UTC_TIMESTAMP() WHERE token_hash=?')->execute([$hash]);
        $st2 = $pdo->prepare('SELECT id,email,name FROM users WHERE id=?');
        $st2->execute([$row['user_id']]);
        return $st2->fetch() ?: null;
    }

    public const REMEMBER_DAYS = 30;
    private const REMEMBER_COOKIE = 'mcn_remember';

    /**
     * "Keep me signed in" token: selector finds the row, the hashed validator is
     * compared in constant time. The validator rotates on every use, so a stolen
     * copy is good once and a half-used cookie is detectable.
     */
    public static function remember(int $userId): void
    {
        self::forgetCookie();
        $selector = bin2hex(random_bytes(12));
        $validator = bin2hex(random_bytes(32));
        $expires = time() + self::REMEMBER_DAYS * 86400;

        Db::pdo()->prepare('INSERT INTO auth_remember (user_id,selector,validator_hash,expires_at)
                VALUES (?,?,?, DATE_ADD(UTC_TIMESTAMP(), INTERVAL ? SECOND))')
            ->execute([$userId, $selector, hash('sha256', $validator), self::REMEMBER_DAYS * 86400]);
        self::setCookie($selector . ':' . $validator, $expires);
    }

    /** Re-authenticate from the cookie and rotate the validator. */
    public static function loginFromCookie(): void
    {
        if (!empty($_SESSION['user_id'])) {
            return;
        }
        $raw = (string) ($_COOKIE[self::REMEMBER_COOKIE] ?? '');
        if (!str_contains($raw, ':')) {
            return;
        }
        [$selector, $validator] = explode(':', $raw, 2);

        $st = Db::pdo()->prepare('SELECT id,user_id,validator_hash FROM auth_remember WHERE selector=? AND expires_at > UTC_TIMESTAMP()');
        $st->execute([$selector]);
        $row = $st->fetch();
        if (!$row || !hash_equals($row['validator_hash'], hash('sha256', $validator))) {
            self::forgetCookie();
            return;
        }

        $pdo = Db::pdo();
        $new = bin2hex(random_bytes(32));
        $pdo->prepare('UPDATE auth_remember SET validator_hash=? WHERE id=?')->execute([hash('sha256', $new), $row['id']]);
        self::setCookie($selector . ':' . $new, time() + self::REMEMBER_DAYS * 86400);

        $_SESSION['user_id'] = (int) $row['user_id'];
        session_regenerate_id(true);
    }

    /** Drop this browser's cookie row (logout). */
    public static function forgetRemember(): void
    {
        $raw = (string) ($_COOKIE[self::REMEMBER_COOKIE] ?? '');
        if (str_contains($raw, ':')) {
            $selector = explode(':', $raw, 2)[0];
            Db::pdo()->prepare('DELETE FROM auth_remember WHERE selector=?')->execute([$selector]);
        }
        self::forgetCookie();
    }

    private static function setCookie(string $value, int $expires): void
    {
        setcookie(self::REMEMBER_COOKIE, $value, [
            'expires' => $expires,
            'path' => '/',
            'secure' => self::isHttps(),
            'httponly' => true,
            'samesite' => 'Lax',
        ]);
    }

    private static function forgetCookie(): void
    {
        setcookie(self::REMEMBER_COOKIE, '', [
            'expires' => time() - 3600,
            'path' => '/',
            'secure' => self::isHttps(),
            'httponly' => true,
            'samesite' => 'Lax',
        ]);
    }

    private static function isHttps(): bool
    {
        return (($_SERVER['HTTPS'] ?? '') === 'on') || (($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https');
    }

    public static function sendMagicLink(string $email, string $raw, string $purpose, string $name = '', bool $remember = false): bool
    {
        $link = Config::siteUrl() . '/verify?token=' . urlencode($raw) . '&purpose=' . $purpose . ($remember ? '&remember=1' : '');
        $tpl = Template::mail('login', ['link' => $link, 'name' => $name ?? '']);
        return Mailer::send($email, $tpl['subject'], $tpl['text'], $tpl['html']);
    }
}
