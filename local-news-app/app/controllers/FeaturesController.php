<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** FeaturesController: route features. */
final class FeaturesController extends Controller
{
    public function index(): void
    {
        View::page('features', [
            'title' => 'Stories behind the headlines',
            'description' => 'In-depth reporting and explainers from local reporters. The context the daily headlines leave out.',
            'canonical' => Config::siteUrl() . '/features',
        ], ['rows' => Articles::list(1, 6, null, null, 'published', 'views', true)['rows']], '/features');
    }
}
