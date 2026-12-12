<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Meta tags + JSON-LD. All values escaped; nothing is trusted from the request. */
final class Seo
{
    /**
     * Build the head meta block.
     *
     * @param array{title:string,description?:string,type?:string,canonical?:string,
     *              image?:string,ld?:array<int,array>,geoRegion?:string,geoPlacename?:string} $meta
     */
    public static function meta(array $meta): string
    {
        $site = Config::siteName();
        $title = Markdown::dateConvert($meta['title']);
        $description = Markdown::dateConvert($meta['description'] ?? ($title . ' | ' . Config::siteTagline()));
        $type = $meta['type'] ?? 'website';
        $url = $meta['canonical'] ?? (Config::siteUrl() . ($_SERVER['REQUEST_URI'] ?? '/'));
        // Facebook and Teams pick whatever <img> they find when og:image is missing, which
        // used to be the 56px masthead badge: hence the blurry preview. Every page now
        // carries a 1200x630 card unless it names its own.
        $image = $meta['image'] ?? '';
        if ($image === '') {
            $image = Config::siteUrl() . '/assets/images/og-1200x630.png';
        }
        $imageAlt = trim((string) ($meta['imageAlt'] ?? '')) ?: $site;

        $h = [];
        $h[] = '<meta name="description" content="' . View::e($description) . '">';
        $h[] = '<meta name="keywords" content="' . View::e(Config::siteKeywords()) . '">';
        $h[] = '<link rel="canonical" href="' . View::e($url) . '">';
        // paginated listings opt in; a plain page passes neither
        if (!empty($meta['prev'])) {
            $h[] = '<link rel="prev" href="' . View::e((string) $meta['prev']) . '">';
        }
        if (!empty($meta['next'])) {
            $h[] = '<link rel="next" href="' . View::e((string) $meta['next']) . '">';
        }
        $h[] = '<meta property="og:site_name" content="' . View::e($site) . '">';
        $h[] = '<meta property="og:title" content="' . View::e($title) . '">';
        $h[] = '<meta property="og:description" content="' . View::e($description) . '">';
        $h[] = '<meta property="og:type" content="' . View::e($type) . '">';
        $h[] = '<meta property="og:url" content="' . View::e($url) . '">';
        $h[] = '<meta property="og:image" content="' . View::e($image) . '">';
        $h[] = '<meta property="og:image:secure_url" content="' . View::e($image) . '">';
        $ext = strtolower(pathinfo(parse_url($image, PHP_URL_PATH) ?: $image, PATHINFO_EXTENSION));
        $type = match ($ext) {
            'png' => 'image/png',
            'webp' => 'image/webp',
            'gif' => 'image/gif',
            default => 'image/jpeg',
        };
        $h[] = '<meta property="og:image:type" content="' . $type . '">';
        $h[] = '<meta property="og:image:width" content="1200">';
        $h[] = '<meta property="og:image:height" content="630">';
        $h[] = '<meta property="og:image:alt" content="' . View::e($imageAlt) . '">';
        $h[] = '<meta name="twitter:card" content="summary_large_image">';
        $h[] = '<meta name="twitter:title" content="' . View::e($title) . '">';
        $h[] = '<meta name="twitter:description" content="' . View::e($description) . '">';
        $h[] = '<meta name="twitter:image" content="' . View::e($image) . '">';
        $h[] = '<meta name="twitter:image:alt" content="' . View::e($imageAlt) . '">';
        $h[] = '<meta name="robots" content="' . (!empty($meta['robots'])
            ? View::e($meta['robots'])
            : 'index,follow,max-image-preview:large,max-snippet:-1') . '">';
        if (!empty($meta['geoRegion'])) {
            $h[] = '<meta name="geo.region" content="' . View::e($meta['geoRegion']) . '">';
            $h[] = '<meta name="geo.placename" content="' . View::e($meta['geoPlacename'] ?? Config::siteLocality()) . '">';
            $h[] = '<meta name="geo.country" content="US">';
        }
        $h[] = '<meta name="author" content="' . View::e($site) . '">';

        $graph = [
            '@context' => 'https://schema.org',
            '@graph' => [
                ['@type' => 'NewsMediaOrganization', 'name' => $site, 'url' => Config::siteUrl(), 'sameAs' => []],
                ['@type' => 'WebSite', 'name' => $site, 'url' => Config::siteUrl()],
            ],
        ];
        $h[] = '<script type="application/ld+json">'
            . json_encode($graph, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE) . '</script>';
        foreach ($meta['ld'] ?? [] as $block) {
            if (isset($block['description'])) {
                $block['description'] = Markdown::dateConvert((string) $block['description']);
            }
            $h[] = '<script type="application/ld+json">'
                . json_encode($block, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE) . '</script>';
        }
        return implode("\n", $h);
    }
}
