<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** HomeController: route home. */
final class HomeController extends Controller
{
    public function index(): void
    {
        $lead = null;
        try {
            $lead = Articles::lead();
        } catch (\Throwable $e) {
            $lead = null;
        }
        $rail = $lead ? Articles::rightNow(7, (int) $lead['id']) : Articles::rightNow(7);
        $sections = [];
        foreach (Articles::topCities(3) as $c) {
            $items = Articles::byCity((int) $c['id'], 3);
            if ($items) {
                $sections[] = ['city' => $c, 'items' => $items];
            }
        }
        $more = Articles::list(1, 12, null, null, 'published', 'meeting_date', true)['rows'];
        // a covered nation is not a city: it gets its own band, and its stories
        // stay on its own page
        $nation = Articles::solo('navajo-nation');
        $nationItems = $nation ? Articles::byCity((int) $nation['id'], 4) : [];

        View::page('home', [
            'title' => Config::siteName(),
            'description' => Config::siteTagline(),
            'type' => 'website',
            'canonical' => Config::siteUrl() . '/',
        ], [
            'lead' => $lead,
            'rail' => $rail,
            'sections' => $sections,
            'more' => $more,
            'nation' => $nationItems ? $nation : null,
            'nationItems' => $nationItems,
        ], '/');
    }
}
