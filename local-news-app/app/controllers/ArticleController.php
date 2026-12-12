<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** ArticleController: route article. */
final class ArticleController extends Controller
{
    public function show(string $state, string $city, string $slug): void
    {
        // Cached article: serve the stored render and skip the database entirely. Only a
        // published story is ever cached, so an unpublished one has to render live.
        if ($slug && ($cached = PageCache::get((string) $slug)) !== null) {
            header('Cache-Control: public, max-age=31536000');
            header('X-Article-Cache: HIT');
            echo $cached;
            return;
        }

        $article = Articles::get((string) $slug);
        if (!$article) {
            (new ErrorsController())->notFound();
            return;
        }
        // an admin previews the review queue through the real page; everyone else 404s
        $live = ($article['status'] ?? '') === 'published';
        if (!$live && Auth::user() === null) {
            (new ErrorsController())->notFound();
            return;
        }

        $urls = Articles::urls((int) $article['id']);
        $primary = '';
        foreach ($urls as $u) {
            if ((int) $u['position'] === 0) {
                $primary = $u['url'];
                break;
            }
        }
        $related = Articles::related($article, 3);
        $canonical = Config::siteUrl() . Articles::articleUrl($article);
        $published = $article['published_at'] ?? $article['meeting_date'] ?? '';

        $ld = [
            '@context' => 'https://schema.org',
            '@type' => 'NewsArticle',
            'headline' => $article['headline'],
            'description' => (string) $article['summary'],
            'datePublished' => $published,
            'dateModified' => $published,
            'author' => ['@type' => 'Organization', 'name' => Config::siteName()],
            'publisher' => ['@type' => 'Organization', 'name' => Config::siteName(), 'sameAs' => [Config::siteUrl()]],
            'mainEntityOfPage' => ['@type' => 'WebPage', '@id' => $canonical],
            'articleSection' => $article['city_name'],
            'image' => array_values(array_filter([Articles::shareImage($article)])),
            'location' => [
                '@type' => 'Place',
                'name' => Articles::cityLabel($article),
                'address' => [
                    '@type' => 'PostalAddress',
                    'addressLocality' => $article['city_name'],
                    'addressRegion' => $article['state'],
                    'addressCountry' => 'US',
                ],
            ],
        ];

        ob_start();
        header('X-Article-Cache: MISS');
        View::page('article', [
            'title' => $article['headline'],
            'description' => (string) $article['summary'],
            'type' => 'article',
            'canonical' => $canonical,
            'ld' => [$ld],
            'geoRegion' => 'US-' . strtoupper((string) $article['state']),
            'geoPlacename' => Articles::cityLabel($article),
            'image' => Articles::shareImage($article),
            'imageAlt' => Articles::shareImageAlt($article),
        ], [
            'article' => $article,
            'urls' => $urls,
            'primary' => $primary,
            'related' => $related,
        ], Articles::articleUrl($article));
        $html = (string) ob_get_clean();

        if ($live) {
            PageCache::put((string) $slug, $html);
        }
        echo $html;
    }
}
