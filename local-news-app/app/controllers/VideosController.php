<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** VideosController: route videos. */
final class VideosController extends Controller
{
    public function index(): void
    {
        View::page('videos', [
            'title' => 'On-the-ground video',
            'description' => 'Council recaps, storm coverage, and community events from the newsroom.',
            'canonical' => Config::siteUrl() . '/videos',
        ], ['rows' => Articles::list(1, 6, null, null, 'published', 'views', true)['rows']], '/videos');
    }
}
