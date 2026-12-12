<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** PrivacyController: route privacy. */
final class PrivacyController extends Controller
{
    public function index(): void
    {
        View::page('privacy', [
            'title' => 'Privacy policy',
            'description' => 'How ' . Config::siteName() . ' collects, uses and protects data, including accounts, comments, bookmarks and advertising cookies.',
            'canonical' => Config::siteUrl() . '/privacy',
        ], [], '');
    }
}
