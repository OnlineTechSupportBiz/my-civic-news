<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** TermsController: route terms. */
final class TermsController extends Controller
{
    public function index(): void
    {
        View::page('terms', [
            'title' => 'Terms of service',
            'description' => 'The terms for using ' . Config::siteName() . ': article licence, accounts, comments, machine-assisted writing, disclaimers and liability.',
            'canonical' => Config::siteUrl() . '/terms',
        ], [], '');
    }
}
