<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
/**
 * CLI health check for a fresh or misbehaving install:
 *
 *   php app/cron/health.php
 *
 * Prints what PHP and MySQL actually report (version, timezones, credentials),
 * then proves the sign-in path end to end with a throwaway token: insert, read
 * back, consume, delete. Exit code 1 if anything a reader needs is broken.
 */

namespace MyCivicNews;

if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit("CLI only\n");
}

define('BASE_PATH', dirname(__DIR__, 2));
define('WEB_ROOT', dirname(BASE_PATH) . '/public_html');
date_default_timezone_set('UTC');
require BASE_PATH . '/app/vendor/autoload.php';
spl_autoload_register(static function (string $class): void {
    foreach (['app/core', 'app/models'] as $dir) {
        $file = BASE_PATH . '/' . $dir . '/' . basename(str_replace('\\', '/', $class)) . '.php';
        if (is_file($file)) {
            require $file;
            return;
        }
    }
});

$fail = 0;
$say = static function (string $label, string $value, bool $ok = true) use (&$fail): void {
    if (!$ok) {
        $fail++;
    }
    printf("%-22s %s%s\n", $label, $value, $ok ? '' : '   <-- check this');
};

$say('php', PHP_VERSION, PHP_VERSION_ID >= 80100);
$say('php timezone', date_default_timezone_get());
$say('env file', is_file(BASE_PATH . '/.env') ? BASE_PATH . '/.env' : 'absent (using Config defaults)');
$say('cache dir', Config::cacheDir(), is_dir(Config::cacheDir()) && is_writable(Config::cacheDir()));
$say('docroot writable', WEB_ROOT, is_writable(WEB_ROOT));

try {
    $pdo = Db::pdo();
    $say('database', Config::dbName() . ' @ ' . Config::dbHost() . ' as ' . Config::dbUser());
} catch (\Throwable $e) {
    $say('database', get_class($e) . ': ' . $e->getMessage(), false);
    echo "\nfailed before the sign-in probe\n";
    exit(1);
}

$say('db version', (string) $pdo->query('SELECT VERSION()')->fetchColumn());

$sessionTz = (string) $pdo->query("SELECT @@session.time_zone")->fetchColumn();
$say('db session tz', $sessionTz, $sessionTz === '+00:00');

$dbNow = (string) $pdo->query('SELECT UTC_TIMESTAMP()')->fetchColumn();
$skew = abs(strtotime($dbNow . ' UTC') - time());
$say('db/php clock skew', $skew . 's', $skew < 300);

foreach (['users', 'login_tokens', 'auth_remember', 'articles', 'cities'] as $table) {
    try {
        $n = (int) $pdo->query('SELECT COUNT(*) FROM ' . $table)->fetchColumn();
        $say('rows ' . $table, (string) $n, $table !== 'users' || $n > 0);
    } catch (\Throwable $e) {
        $say('rows ' . $table, get_class($e) . ': ' . $e->getMessage(), false);
    }
}

// sign-in round trip: a token that cannot be inserted, or comes back expired,
// is exactly the "check your email" loop this script exists to catch
$userId = $pdo->query('SELECT id FROM users ORDER BY id LIMIT 1')->fetchColumn();
if ($userId === false) {
    $say('token probe', 'no users row to attach a token to', false);
} else {
    try {
        $raw = Auth::createToken((int) $userId, 'login', 15);
        $row = Auth::consumeToken($raw, 'login');
        $say('token probe', $row === null ? 'inserted but not accepted as valid' : 'inserted, valid and consumed', $row !== null);
        $pdo->prepare('DELETE FROM login_tokens WHERE token_hash=?')->execute([hash('sha256', $raw)]);
    } catch (\Throwable $e) {
        $say('token probe', get_class($e) . ': ' . $e->getMessage(), false);
    }
}

$say('mail transport', Config::mailTransport() . ' (from ' . Config::mailFrom() . ')');
$say('site url', Config::siteUrl());
$say('debug mode', Config::env('APP_DEBUG', '0') === '1' ? 'on' : 'off');

echo $fail === 0 ? "\nall checks passed\n" : "\n$fail check(s) failed\n";
exit($fail === 0 ? 0 : 1);
