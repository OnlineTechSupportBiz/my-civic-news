<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** File page cache for rendered articles. Directory comes from Config. */
final class PageCache
{
    /**
     * Signed-in readers see a different shell (profile icon, sign-out), so the
     * two variants get separate files. The comment thread is outside either.
     */
    public static function key(string $slug): string
    {
        $suffix = empty($_SESSION['user_id']) ? '' : '-member';
        // a stylesheet or script change must not be served from a page rendered against the old one
        $css = View::assetVersion('/assets/css/main.css');
        $js = View::assetVersion('/assets/js/app.js');
        return preg_replace('/[^a-z0-9-]/', '', strtolower($slug))
            . ($css !== '' ? '-v' . $css : '')
            . ($js !== '' ? '-j' . $js : '') . $suffix . '.html';
    }

    public static function path(string $slug): string
    {
        return Config::cacheDir() . self::key($slug);
    }

    public static function get(string $slug): ?string
    {
        $p = self::path($slug);
        if (!is_file($p)) {
            return null;
        }
        $ttl = Config::pageCacheTtl();
        if ($ttl > 0 && (time() - (int) filemtime($p)) > $ttl) {
            // key() strips everything but [a-z0-9-] and appends a fixed suffix, so the worst
            // a hostile slug can do is name a file in the cache dir; assert it stays that way
            if (basename($p) === self::key($slug)) {
                @unlink($p); // nosemgrep: php.lang.security.unlink-use.unlink-use
            }
            return null;
        }
        return (string) file_get_contents($p);
    }

    public static function put(string $slug, string $html): void
    {
        $dir = Config::cacheDir();
        if (!is_dir($dir) && !@mkdir($dir, 0755, true) && !is_dir($dir)) {
            return;
        }
        @file_put_contents(self::path($slug), $html);
    }
}
