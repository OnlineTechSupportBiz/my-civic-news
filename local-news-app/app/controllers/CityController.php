<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** CityController: one city's stories, newest meeting first. */
final class CityController extends Controller
{
    public function index(string $state, string $city): void
    {
        $cityRow = Articles::cityByStateSlug((string) $state, (string) $city);
        if (!$cityRow) {
            (new ErrorsController())->notFound();
            return;
        }

        $page = max(1, min((int) ($_GET['page'] ?? 1), 100000));
        $size = 10;
        try {
            // meeting_date, newest first: a document dated later is a later meeting
            $data = Articles::list($page, $size, null, (int) $cityRow['id'], 'published', 'meeting_date');
        } catch (\Throwable $e) {
            $data = ['rows' => [], 'total' => 0];
        }
        $pages = max(1, (int) ceil($data['total'] / $size));
        $lead = $data['rows'][0] ?? null;
        $rest = array_slice($data['rows'], 1);
        $stateName = Articles::stateName($cityRow['state'] ?? null);

        View::page('city', [
            'title' => Articles::cityLabel($cityRow) . ' council news',
            'description' => 'Council decisions, meeting agendas, and community stories from '
                . Articles::cityLabel($cityRow) . '. Verified facts, updated daily.',
            'canonical' => Config::siteUrl() . Articles::cityUrl($cityRow) . ($page > 1 ? '?page=' . $page : ''),
            'geoRegion' => 'US-' . strtoupper((string) $cityRow['state']),
            'geoPlacename' => Articles::cityLabel($cityRow),
            'image' => Articles::shareImage($cityRow),
            'imageAlt' => Articles::shareImageAlt($cityRow),
        ], [
            'cityRow' => $cityRow,
            'lead' => $lead,
            'rows' => $rest,
            'page' => $page,
            'pages' => $pages,
            'total' => $data['total'],
            'stateName' => $stateName,
        ], Articles::cityUrl($cityRow));
    }
}
