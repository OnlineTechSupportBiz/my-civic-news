<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** SearchController: route search. */
final class SearchController extends Controller
{
    /** A GET parameter as one string, whatever shape it arrived in. */
    private function param(string $key, int $max): string
    {
        $v = $_GET[$key] ?? '';
        if (is_array($v)) {
            $first = reset($v);
            $v = is_string($first) || is_int($first) ? (string) $first : '';
        }
        return mb_substr(trim((string) $v), 0, $max);
    }

    public function index(): void
    {
        // an unauthenticated search costs a count plus a page query, so cap it; signed-in
        // readers are working the site and get a pass
        if (!Auth::user() && Throttle::over('search', 40, 60)) {
            $wait = Throttle::retryAfter('search', 40, 60);
            header('Retry-After: ' . $wait);
            (new ErrorsController())->tooMany($wait);
            return;
        }

        $q = $this->param('q', 200);
        $stateIn = preg_replace('/[^a-z]/', '', strtolower($this->param('state', 8))) ?? '';
        $citySlug = preg_replace('/[^a-z0-9-]/', '', strtolower($this->param('city', 80))) ?? '';
        if (strlen($stateIn) !== 2) {
            $stateIn = '';
        }
        $page = max(1, min((int) $this->param('page', 12), 100000));
        $size = 10;
        $cityRow = null;
        if ($stateIn && $citySlug) {
            $cityRow = Articles::cityByStateSlug($stateIn, $citySlug);
        }
        // a city typed into the box wins over the select, which always submits its
        // first city whether or not it was used
        $auto = $q !== '' ? Articles::cityByQuery($q) : null;
        if ($auto) {
            $cityRow = $auto;
            $stateIn = (string) $auto['state'];
            $citySlug = (string) $auto['slug'];
        }

        try {
            $data = Articles::list($page, $size, $q, $cityRow ? (int) $cityRow['id'] : null, 'published', 'latest', !$cityRow);
        } catch (\Throwable $e) {
            $data = ['rows' => [], 'total' => 0];
        }
        $pages = max(1, (int) ceil($data['total'] / $size));

        View::page('search', [
            'title' => 'Search results' . ($cityRow ? ' for ' . $cityRow['name'] : ''),
            'description' => 'Search results' . ($cityRow ? ' for ' . $cityRow['name'] : '')
                . ($q !== '' ? ' matching "' . $q . '"' : '') . '. Council decisions and community stories.',
            'canonical' => Config::siteUrl() . '/search',
        ], [
            'q' => $q,
            'rows' => $data['rows'],
            'total' => $data['total'],
            'page' => $page,
            'pages' => $pages,
            'stateSel' => $stateIn,
            'citySel' => $citySlug,
            'cityRow' => $cityRow,
        ], '/search');
    }
}
