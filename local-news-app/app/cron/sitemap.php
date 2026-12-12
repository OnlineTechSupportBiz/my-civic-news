<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
/**
 * Daily sitemap builder. Run it from cron on the web host, never from the web:
 *
 *   45 4 * * * /usr/bin/php /path/to/local-news-app/app/cron/sitemap.php
 *
 * Every setting comes from BASE_PATH/.env, which sits outside the document root:
 * no DB or SITE_URL exports belong in the crontab. Real environment variables
 * still win over the file, so DOC_ROOT=... handles a non-standard layout.
 *
 * Writes sitemap.xml (and sitemap.xml.gz) plus robots.txt into the document
 * root, atomically. A lock file stops overlapping runs, and the URL list is
 * capped below the 50k protocol limit.
 */

namespace MyCivicNews;

if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit("CLI only\n");
}

define('BASE_PATH', dirname(__DIR__, 2));
// the document root is a sibling of the app directory; DOC_ROOT covers other layouts
define('WEB_ROOT', rtrim(getenv('DOC_ROOT') ?: dirname(BASE_PATH) . '/public_html', '/'));
// every stored instant is UTC, and the cron host's php.ini decides nothing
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

const MAX_URLS = 45000;

if (!is_dir(WEB_ROOT)) {
    fwrite(STDERR, "Document root not found: " . WEB_ROOT . " (set DOC_ROOT=... in the environment)\n");
    exit(1);
}
// credentials and the canonical host come from BASE_PATH/.env, or from the real environment
if (getenv('DB_HOST') === false && !is_file(BASE_PATH . '/.env')) {
    fwrite(STDERR, "No database settings: create " . BASE_PATH . "/.env with DB_* and SITE_URL\n");
    exit(1);
}
$lockDir = BASE_PATH . '/app/cache';
if (!is_dir($lockDir) && !@mkdir($lockDir, 0775, true) && !is_dir($lockDir)) {
    fwrite(STDERR, "Cannot create lock directory: " . $lockDir . "\n");
    exit(1);
}

$root = WEB_ROOT . '/';
$lock = fopen($lockDir . '/sitemap.lock', 'c');
if ($lock === false || !flock($lock, LOCK_EX | LOCK_NB)) {
    fwrite(STDERR, "Another sitemap run holds the lock, exiting.\n");
    exit(2);
}

$site = rtrim(Config::siteUrl(), '/');
// a wrong SITE_URL silently bakes the wrong host into every <loc> and into robots.txt
$siteHost = (string) parse_url($site, PHP_URL_HOST);
if (in_array($siteHost, ['127.0.0.1', 'localhost', '::1'], true)) {
    fwrite(STDERR, "WARNING: SITE_URL is {$site}. Pass SITE_URL=https://yourdomain when building for production.\n");
}
$now = gmdate('c');
$pdo = Db::pdo();

/** @var array<int, array{0:string,1:string,2:string}> $entries loc, lastmod, changefreq */
$entries = [];
$add = static function (string $path, string $lastmod, string $freq, string $priority) use (&$entries, $site): void {
    $entries[] = [$site . $path, $lastmod, $freq, $priority];
};

// standing pages
$add('/', $now, 'hourly', '1.0');
$add('/latest', $now, 'hourly', '0.9');
$add('/top-stories', $now, 'daily', '0.8');
$add('/features', $now, 'daily', '0.6');
$add('/videos', $now, 'daily', '0.6');
$add('/subscribe', $now, 'monthly', '0.4');
$add('/privacy', $now, 'yearly', '0.2');
$add('/terms', $now, 'yearly', '0.2');
$add('/sponsors', $now, 'monthly', '0.4');

// state index pages: one per state that has published coverage
$states = $pdo->query(
    "SELECT DISTINCT c.state
     FROM cities c JOIN articles a ON a.city_id = c.id AND a.status = 'published'
     WHERE c.enabled = 1
     ORDER BY c.state"
)->fetchAll();

foreach ($states as $s) {
    $add('/' . strtolower($s['state']), $now, 'daily', '0.6');
}

// city listing pages that actually hold published stories
$cities = $pdo->query(
    "SELECT c.slug, c.state, MAX(a.published_at) AS latest
     FROM cities c JOIN articles a ON a.city_id = c.id AND a.status = 'published'
     WHERE c.enabled = 1
     GROUP BY c.id, c.slug, c.state
     ORDER BY latest DESC"
)->fetchAll();

foreach ($cities as $c) {
    $add('/' . strtolower($c['state']) . '/' . $c['slug'], stamp($c['latest']), 'daily', '0.7');
}

// articles, newest first, capped
$room = MAX_URLS - count($entries);
$st = $pdo->prepare(
    "SELECT c.slug AS city, c.state, a.slug, a.published_at
     FROM articles a JOIN cities c ON c.id = a.city_id
     WHERE a.status = 'published' AND c.enabled = 1
     ORDER BY a.published_at DESC, a.id DESC
     LIMIT " . max(0, $room)
);
$st->execute();

foreach ($st as $a) {
    $add('/' . strtolower($a['state']) . '/' . $a['city'] . '/' . $a['slug'], stamp($a['published_at']), 'weekly', '0.5');
}

$xml = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
    . "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n";
foreach ($entries as [$loc, $lastmod, $freq, $prio]) {
    $xml .= "  <url><loc>" . htmlspecialchars($loc, ENT_XML1 | ENT_QUOTES, 'UTF-8') . "</loc>"
        . "<lastmod>" . $lastmod . "</lastmod>"
        . "<changefreq>" . $freq . "</changefreq>"
        . "<priority>" . $prio . "</priority></url>\n";
}
$xml .= "</urlset>\n";

$robots = "User-agent: *\n"
    . "Disallow: /admin\n"
    . "Disallow: /profile\n"
    . "Disallow: /search\n"
    . "Allow: /\n\n"
    . "Sitemap: " . $site . "/sitemap.xml\n";

// atomic: write siblings, then rename over the live files
writeAtomic($root . 'sitemap.xml', $xml);
writeAtomic($root . 'robots.txt', $robots);

$gz = gzencode($xml, 6);
if ($gz !== false) {
    writeAtomic($root . 'sitemap.xml.gz', $gz);
}

flock($lock, LOCK_UN);

fwrite(STDOUT, sprintf(
    "%s wrote %d urls (%d cities) for %s: sitemap.xml, sitemap.xml.gz, robots.txt\n",
    gmdate('Y-m-d H:i:s'),
    count($entries),
    count($cities),
    $site
));
exit(0);

function writeAtomic(string $path, string $data): void
{
    $tmp = $path . '.' . getmypid() . '.tmp';
    if (file_put_contents($tmp, $data) === false) {
        throw new \RuntimeException('Cannot write ' . $tmp);
    }
    chmod($tmp, 0644);
    if (!rename($tmp, $path)) {
        if (str_starts_with($tmp, WEB_ROOT . '/')) {
            @unlink($tmp); // nosemgrep: php.lang.security.unlink-use.unlink-use
        }
        throw new \RuntimeException('Cannot move into place: ' . $path);
    }
}

/** W3C datetime, clamped to now so a future-dated article cannot lie to crawlers. */
function stamp(?string $value): string
{
    $ts = $value ? strtotime($value . ' UTC') : false;
    if ($ts === false) {
        return gmdate('c');
    }
    return gmdate('c', min($ts, time()));
}
