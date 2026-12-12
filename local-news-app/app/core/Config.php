<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/**
 * Central configuration. Every value is overridable from the environment so the
 * deployed site can move paths and credentials without a code edit.
 */
final class Config
{
    /**
     * Read BASE_PATH/.env once: KEY=value lines, # comments, optional single or
     * double quotes. Values already present in the real environment win, so a
     * vhost SetEnv or crontab export is never overridden by the file.
     */
    private static function loadEnvFile(): void
    {
        static $done = false;
        if ($done) {
            return;
        }
        $done = true;
        $root = defined('BASE_PATH') ? BASE_PATH : dirname(__DIR__, 2);
        $file = $root . '/.env';
        if (!is_file($file) || !is_readable($file)) {
            return;
        }
        $lines = file($file, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
        if ($lines === false) {
            return;
        }
        foreach ($lines as $line) {
            $line = trim($line);
            if ($line === '' || $line[0] === '#' || !str_contains($line, '=')) {
                continue;
            }
            [$key, $value] = explode('=', $line, 2);
            $key = trim($key);
            if ($key === '' || !preg_match('/^[A-Za-z_][A-Za-z0-9_]*$/', $key)) {
                continue;
            }
            $value = trim($value);
            $len = strlen($value);
            if ($len >= 2 && ($value[0] === '"' || $value[0] === "'") && $value[$len - 1] === $value[0]) {
                $value = substr($value, 1, -1);
            }
            if (getenv($key) !== false || isset($_ENV[$key]) || isset($_SERVER[$key])) {
                continue;
            }
            putenv($key . '=' . $value);
            $_ENV[$key] = $value;
        }
    }

    public static function env(string $key, ?string $default = null): ?string
    {
        self::loadEnvFile();
        $v = getenv($key);
        if ($v === false || $v === '') {
            $v = $_ENV[$key] ?? $_SERVER[$key] ?? null;
        }
        return ($v === null || $v === '') ? $default : (string) $v;
    }

    public static function dbHost(): string { return self::env('DB_HOST', '127.0.0.1'); }
    public static function dbPort(): int { return (int) self::env('DB_PORT', '3306'); }
    public static function dbName(): string { return self::env('DB_NAME', 'mycivicnews_local_news'); }
    public static function dbUser(): string { return self::env('DB_USER', 'mycivicnews_user'); }
    public static function dbPass(): string { return self::env('DB_PASS', 'JfxG3e0DT-BDy)K7!G'); }

    /** Page-cache directory. Relative values resolve against the project root. */
    public static function cacheDir(): string
    {
        $dir = self::env('CACHE_DIR', 'app/cache');
        if ($dir === null) {
            $dir = 'app/cache';
        }
        if ($dir[0] !== '/') {
            $dir = BASE_PATH . '/' . trim($dir, '/');
        }
        return rtrim($dir, '/') . '/';
    }

    /** Seconds a cached article stays fresh; 0 keeps it forever. */
    public static function pageCacheTtl(): int
    {
        return max(0, (int) self::env('PAGE_CACHE_TTL', '0'));
    }

    public static function siteName(): string { return self::env('SITE_NAME', 'My Civic News'); }
    public static function siteSubtitle(): string { return self::env('SITE_SUBTITLE', 'Local News'); }
    public static function siteUrl(): string { return rtrim(self::env('SITE_URL', 'https://mycivicnews.com'), '/'); }
    public static function siteTagline(): string
    {
        return self::env('SITE_TAGLINE', 'Local council news, city government updates, and community stories from towns and cities across the United States. Real headlines, verified facts.');
    }
    public static function siteKeywords(): string
    {
        return self::env('SITE_KEYWORDS', 'local news, council news, city council, city hall, local politics, municipal government, city council meetings, local headlines, breaking news, towns, communities');
    }
    public static function siteLocality(): string { return self::env('SITE_LOCALITY', 'United States'); }
    /** Mail transport: smtp | mail | log. */
    public static function mailTransport(): string
    {
        $t = strtolower((string) self::env('MAIL_TRANSPORT', 'smtp'));
        return in_array($t, ['smtp', 'mail', 'log'], true) ? $t : 'smtp';
    }
    public static function smtpHost(): string { return (string) self::env('SMTP_HOST', ''); }
    public static function smtpPort(): int { return (int) self::env('SMTP_PORT', '465'); }
    public static function smtpUser(): string { return (string) self::env('SMTP_USER', ''); }
    public static function smtpPass(): string { return (string) self::env('SMTP_PASS', ''); }
    /** 'tls' (STARTTLS), 'ssl' (implicit) or '' for plaintext. */
    public static function smtpSecure(): string
    {
        $s = strtolower((string) self::env('SMTP_SECURE', 'ssl'));
        return in_array($s, ['tls', 'ssl'], true) ? $s : '';
    }
    public static function smtpTimeout(): int { return (int) self::env('SMTP_TIMEOUT', '15'); }
    /** Display timezone. Timestamps are stored UTC. */
    /**
     * Comma separated IPs/CIDRs whose forwarded header we believe. Empty means
     * the app faces the internet directly and the header is ignored.
     */
    public static function trustedProxies(): array
    {
        $raw = self::env('TRUSTED_PROXIES', '');
        if ($raw === '') {
            return [];
        }
        return array_values(array_filter(array_map('trim', explode(',', $raw))));
    }

    public static function mailDebug(): int { return (int) self::env('MAIL_DEBUG', '0'); } // 0-4, PHPMailer SMTPDebug
    public static function mailFrom(): string { return (string) self::env('MAIL_FROM', ''); }
    public static function mailFromName(): string { return (string) self::env('MAIL_FROM_NAME', ''); }
    /** Contact for privacy/data requests. */
    public static function privacyEmail(): string { return self::env('PRIVACY_EMAIL', 'contact@mycivicnews.com'); }
    public static function privacyUpdated(): string { return self::env('PRIVACY_UPDATED', 'November 13, 2026'); }
    public static function termsUpdated(): string { return self::env('TERMS_UPDATED', 'November 13, 2026'); }
    /** Where sponsorship enquiries go. */
    public static function sponsorEmail(): string { return self::env('SPONSOR_EMAIL', self::privacyEmail()); }
    /** Legal operator of the site. */
    public static function operator(): string { return self::env('SITE_OPERATOR', self::siteName()); }
    public static function loginTtlMin(): int { return (int) self::env('LOGIN_TTL_MIN', '15'); }
    public static function resetTtlMin(): int { return (int) self::env('RESET_TTL_MIN', '60'); }
}
