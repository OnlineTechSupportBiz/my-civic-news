<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** ErrorsController: route not-found. */
final class ErrorsController extends Controller
{
    public function notFound(): void
    {
        http_response_code(404);
        View::page('not-found', [
            'title' => 'Page not found',
            'description' => 'That page is not here.',
            'canonical' => Config::siteUrl() . ($_SERVER['REQUEST_URI'] ?? '/'),
        ], [], '');
    }

    /** 429 for the throttled public endpoints. */
    public function tooMany(int $retry = 60): void
    {
        http_response_code(429);
        View::page('too-many', [
            'title' => "You're searching fast",
            'description' => 'Search takes 40 lookups a minute per reader.',
            'canonical' => Config::siteUrl() . '/search',
            'robots' => 'noindex,follow',
        ], ['retry' => $retry], '');
    }
}
