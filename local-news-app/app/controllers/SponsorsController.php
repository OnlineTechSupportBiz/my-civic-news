<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** SponsorsController: route sponsors. */
final class SponsorsController extends Controller
{
    public function index(): void
    {
        View::page('sponsors', [
            'title' => 'Advertise with us',
            'description' => 'Advertise on ' . Config::siteName() . ': display placement, city sponsorship, newsletter and section sponsorship for local businesses, at rates that pay for the reporting.',
            'canonical' => Config::siteUrl() . '/sponsors',
        ], [], '');
    }
}
