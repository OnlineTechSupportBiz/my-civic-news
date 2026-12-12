<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** TopStoriesController: route top-stories. */
final class TopStoriesController extends Controller
{
    public function index(): void
    {
        $page = max(1, min((int) ($_GET['page'] ?? 1), 100000));
        $size = 10;
        $cityRow = null;
        if (!empty($_GET['state']) && !empty($_GET['city'])) {
            $cityRow = Articles::cityByStateSlug((string) $_GET['state'], (string) $_GET['city']);
        }
        try {
            $data = Articles::list($page, $size, null, $cityRow ? (int) $cityRow['id'] : null, 'published', 'views', !$cityRow);
        } catch (\Throwable $e) {
            $data = ['rows' => [], 'total' => 0];
        }
        $pages = max(1, (int) ceil($data['total'] / $size));

        View::page('top-stories', [
            'title' => 'Top stories' . ($cityRow ? ' in ' . Articles::cityLabel($cityRow) : ''),
            'description' => "Today's most-read council headlines" . ($cityRow ? ' from ' . Articles::cityLabel($cityRow) : '')
                . '. Breaking news, city votes, budgets, and community stories. Verified facts, updated daily.',
            'canonical' => Config::siteUrl() . '/top-stories',
        ], [
            'rows' => $data['rows'],
            'page' => $page,
            'pages' => $pages,
            'total' => $data['total'],
            'cityRow' => $cityRow,
        ], '/top-stories');
    }
}
