<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/**
 * One place for session and response hardening. Cookie flags are set before the
 * session starts; the header set is the baseline every response carries.
 */
final class Security
{
    public const SESSION_NAME = 'mcnsid';

    public static function isHttps(): bool
    {
        if (($_SERVER['HTTPS'] ?? '') === 'on' || (int) ($_SERVER['SERVER_PORT'] ?? 0) === 443) {
            return true;
        }
        // only from a proxy we listed: anyone can send this header
        return self::behindTrustedProxy() && ($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https';
    }

    /** Is the request coming from one of TRUSTED_PROXIES (exact IP or CIDR)? */
    public static function behindTrustedProxy(): bool
    {
        $remote = (string) ($_SERVER['REMOTE_ADDR'] ?? '');
        $remoteBin = $remote !== '' ? (string) @inet_pton($remote) : '';
        if ($remoteBin === '') {
            return false;
        }
        foreach (Config::trustedProxies() as $entry) {
            if (self::matchesCidr($remoteBin, $entry)) {
                return true;
            }
        }
        return false;
    }

    /** Client address: the forwarded hop only when a trusted proxy vouches for it. */
    public static function clientIp(): string
    {
        if (self::behindTrustedProxy()) {
            $chain = explode(',', (string) ($_SERVER['HTTP_X_FORWARDED_FOR'] ?? ''));
            $first = filter_var(trim($chain[0]), FILTER_VALIDATE_IP);
            if ($first !== false) {
                return $first;
            }
        }
        $remote = filter_var((string) ($_SERVER['REMOTE_ADDR'] ?? ''), FILTER_VALIDATE_IP);
        return $remote === false ? '' : $remote;
    }

    private static function matchesCidr(string $remoteBin, string $entry): bool
    {
        if (!str_contains($entry, '/')) {
            $bin = @inet_pton($entry);
            return $bin !== false && $bin === $remoteBin;
        }
        [$net, $bits] = explode('/', $entry, 2);
        if (!ctype_digit($bits)) {
            return false;
        }
        $netBin = @inet_pton($net);
        $len = (int) $bits;
        if ($netBin === false || strlen($netBin) !== strlen($remoteBin) || $len > strlen($netBin) * 8) {
            return false;
        }
        $whole = intdiv($len, 8);
        if ($whole > 0 && substr($netBin, 0, $whole) !== substr($remoteBin, 0, $whole)) {
            return false;
        }
        $rest = $len % 8;
        if ($rest === 0) {
            return true;
        }
        $mask = chr(0xFF << (8 - $rest) & 0xFF);
        return (ord($netBin[$whole]) & ord($mask)) === (ord($remoteBin[$whole]) & ord($mask));
    }

    public static function startSession(): void
    {
        ini_set('session.use_strict_mode', '1');
        // PHP 8.4 deprecated changing these: it issues 32 hex characters (128 bits)
        // of its own, which is plenty, so the knobs only exist for older engines
        if (PHP_VERSION_ID < 80400) {
            ini_set('session.use_only_cookies', '1');
            ini_set('session.sid_length', '48');
            ini_set('session.sid_bits_per_character', '5');
        }
        ini_set('session.gc_maxlifetime', '86400');
        session_name(self::SESSION_NAME);
        session_set_cookie_params([
            'lifetime' => 0,
            'path' => '/',
            'domain' => '',
            'secure' => self::isHttps(),
            'httponly' => true,
            'samesite' => 'Lax',
        ]);
        session_start();
    }

    /** Headers that cost nothing and close the usual classes of bug. */
    public static function headers(): void
    {
        // the PHP version belongs in php.ini, not in every response
        header_remove('X-Powered-By');
        header('X-Content-Type-Options: nosniff');
        header('X-Frame-Options: SAMEORIGIN');
        header('Referrer-Policy: strict-origin-when-cross-origin');
        header('Permissions-Policy: geolocation=(), microphone=(), camera=(), interest-cohort=()');
        header('Cross-Origin-Opener-Policy: same-origin');
        header('Cross-Origin-Resource-Policy: same-origin');
        header(
            "Content-Security-Policy: default-src 'self'; "
            . "img-src 'self' data:; "
            // inline style attributes are used across the views, so style-src keeps
            // 'unsafe-inline'; scripts are all same-origin files and data blocks, so
            // script-src does not need it
            . "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            . "font-src 'self' https://fonts.gstatic.com; "
            . "script-src 'self'; "
            . "connect-src 'self'; "
            . "form-action 'self'; "
            . "frame-ancestors 'self'; "
            . "base-uri 'self'; "
            . "object-src 'none'"
        );
        if (self::isHttps()) {
            header('Strict-Transport-Security: max-age=15552000; includeSubDomains');
        }
    }

    /** Is this a same-site absolute *path* (blocks //evil.com)? */
    public static function safeRedirect(string $to): string
    {
        if ($to === '' || $to[0] !== '/') {
            return '';
        }
        if (str_starts_with($to, '//') || str_starts_with($to, '/\\') || preg_match('/[\r\n\t]/', $to)) {
            return '';
        }
        return $to;
    }
}
