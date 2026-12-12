<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** LatestController: route latest. */
final class LatestController extends Controller
{
    public function index(): void
    {
        // /latest-story: newest published story, always rendered fresh.
        $st = Db::pdo()->query("SELECT slug FROM articles WHERE status='published'
            ORDER BY meeting_date DESC, published_at DESC, id DESC LIMIT 1");
        $row = $st ? $st->fetch() : null;
        if (!$row) {
            (new ErrorsController())->notFound();
            return;
        }
        $article = Articles::get((string) $row['slug']);
        if (!$article) {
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
        View::page('article', [
            'title' => $article['headline'],
            'description' => (string) $article['summary'],
            'type' => 'article',
            'canonical' => Config::siteUrl() . Articles::articleUrl($article),
            'geoRegion' => 'US-' . strtoupper((string) $article['state']),
            'geoPlacename' => Articles::cityLabel($article),
        ], [
            'article' => $article,
            'urls' => $urls,
            'primary' => $primary,
            'related' => Articles::related($article, 3),
        ], Articles::articleUrl($article));
    }

    /** /latest: every published story, newest first, ten to a page. */
    public function all(): void
    {
        $page = max(1, min((int) ($_GET['page'] ?? 1), 5000));
        $size = 10;
        try {
            $data = Articles::list($page, $size, null, null, 'published', 'meeting_date', true);
        } catch (\Throwable $e) {
            $data = ['rows' => [], 'total' => 0];
        }
        $pages = max(1, (int) ceil($data['total'] / $size));

        $canonical = Config::siteUrl() . '/latest' . ($page > 1 ? '?page=' . $page : '');
        View::page('latest-all', [
            'title' => $page > 1 ? 'Latest stories, page ' . $page : 'Latest stories',
            'description' => 'Every published story from Arizona council meetings, newest first.',
            'canonical' => $canonical,
            'prev' => $page > 1 ? Config::siteUrl() . '/latest' . ($page > 2 ? '?page=' . ($page - 1) : '') : '',
            'next' => $page < $pages ? Config::siteUrl() . '/latest?page=' . ($page + 1) : '',
        ], [
            'rows' => $data['rows'],
            'total' => $data['total'],
            'page' => $page,
            'pages' => $pages,
        ], '/latest');
    }
}
