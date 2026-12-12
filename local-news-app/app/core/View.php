<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Rendering: page shell, partials, escaping. */
final class View
{
    public static function e(?string $s): string
    {
        return htmlspecialchars((string) $s, ENT_QUOTES, 'UTF-8');
    }

    /** Render a page inside the shell. */
    public static function page(string $name, array $meta, array $vars = [], string $active = ''): void
    {
        self::head($meta, $active);
        self::render($name, $vars);
        self::foot();
    }

    public static function render(string $name, array $vars = []): void
    {
        $file = BASE_PATH . '/app/views/pages/' . $name . '.php';
        if (!is_file($file)) {
            http_response_code(500);
            echo 'Missing page: ' . self::e($name);
            return;
        }
        (static function (string $__file, array $__vars): void {
            extract($__vars, EXTR_SKIP);
            require $__file;
        })($file, $vars);
    }

    public static function partial(string $name, array $vars = []): void
    {
        $file = BASE_PATH . '/app/views/' . $name . '.php';
        if (!is_file($file)) {
            return;
        }
        (static function (string $__file, array $__vars): void {
            extract($__vars, EXTR_SKIP);
            require $__file;
        })($file, $vars);
    }

    /**
     * Cache-busting URL for a local asset: /assets/css/main.css?v=1a2b3c4d
     * The token is derived from the file's mtime and size, so replacing a file on the
     * server changes the URL automatically and no manual version number can go stale.
     */
    public static function assetVersion(string $path): string
    {
        $file = WEB_ROOT . '/' . ltrim($path, '/');
        return is_file($file) ? substr(md5(filemtime($file) . ':' . filesize($file)), 0, 10) : '';
    }

    public static function asset(string $path): string
    {
        $v = self::assetVersion($path);
        return $v === '' ? $path : $path . '?v=' . $v;
    }

    public static function head(array $meta, string $active = ''): void
    {
        $user = Auth::user();
        echo '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">';
        echo '<meta name="viewport" content="width=device-width, initial-scale=1.0">';
        echo '<title>' . self::e($meta['title']) . ' | ' . self::e(Config::siteName()) . '</title>';
        echo Seo::meta($meta);
        echo '<link rel="icon" href="/assets/images/favicon.png" sizes="32x32">';
        echo '<link rel="alternate" type="application/rss+xml" title="' . self::e(Config::siteName()) . ' RSS" href="/rss.xml">';
        echo '<link rel="apple-touch-icon" href="/assets/images/logo-180.png">';
        echo '<link rel="preconnect" href="https://fonts.googleapis.com">';
        echo '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>';
        echo '<link href="https://fonts.googleapis.com/css2?family=Spectral:wght@600;700;800&family=Archivo:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">';
        echo '<link rel="stylesheet" href="' . self::e(self::asset('/assets/css/main.css')) . '"></head><body>';
        self::partial('topbar', ['user' => $user]);
        self::partial('masthead', ['active' => $active, 'user' => $user]);
        self::partial('ticker');
        echo '<main class="wrap page">';
    }

    public static function foot(): void
    {
        echo '</main>';
        self::partial('footer', ['user' => Auth::user()]);
        echo '<script src="' . self::e(self::asset('/assets/js/app.js')) . '" defer></script></body></html>';
    }

    /**
     * Cover image for a story: the city's Arizona flag card when one exists, otherwise the
     * deterministic type tile (city initials on one of seven palettes) as a fallback.
     */
    public static function cover(string $seed, string $alt = '', string $class = '', string $city = '',
                                 string $citySlug = ''): string
    {
        $slug = $citySlug !== '' ? $citySlug : self::slug($city);
        if ($slug !== '' && is_file(WEB_ROOT . '/assets/images/cities/az/' . $slug . '.webp')) {
            $label = $city !== '' ? $city . ', AZ' : ($alt !== '' ? $alt : $slug);
            // the lead image is the largest above-the-fold element: do not defer it
            $eager = str_contains($class, 'lead-img');
            return '<img class="cover cover-img' . ($class !== '' ? ' ' . self::e($class) : '') . '"'
                . ' src="/assets/images/cities/az/' . self::e($slug) . '.webp"'
                . ' alt="' . self::e($label) . '" width="1600" height="900"'
                . ' loading="' . ($eager ? 'eager' : 'lazy') . '"'
                . ($eager ? ' fetchpriority="high"' : '') . ' decoding="async">';
        }

        $tone = abs((int) crc32($seed)) % 7;
        $mark = self::initials($city !== '' ? $city : $alt);
        return '<span class="cover ' . self::e($class) . ' tone-' . $tone . '" role="img" aria-label="'
            . self::e($alt !== '' ? $alt : $mark) . '"><span class="cover-mark" aria-hidden="true">'
            . self::e($mark) . '</span></span>';
    }

    /** "St. Johns" to "st-johns" — only a fallback, callers normally pass the real slug. */
    private static function slug(string $name): string
    {
        $slug = strtolower(trim(preg_replace('/[^A-Za-z0-9]+/', '-', $name) ?? '', '-'));
        return $slug;
    }

    private static function initials(string $name): string
    {
        $parts = preg_split('/[^A-Za-z]+/', $name, -1, PREG_SPLIT_NO_EMPTY) ?: [];
        $out = '';
        foreach (array_slice($parts, 0, 2) as $p) {
            $out .= strtoupper($p[0]);
        }
        return $out !== '' ? $out : 'CN';
    }
}
