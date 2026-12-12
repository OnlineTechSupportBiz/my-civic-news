<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** AdminSubscribersController: route admin-subscribers. */
final class AdminSubscribersController extends Controller
{
    public function index(): void
    {
        $user = Auth::requireAdmin();
        $rows = Db::pdo()->query('SELECT email,status,created_at,confirmed_at,unsubscribed_at
            FROM newsletter_subscribers ORDER BY id DESC LIMIT 500')->fetchAll();

        View::page('admin-subscribers', [
            'title' => 'Subscribers',
            'robots' => 'noindex',
        ], ['user' => $user, 'rows' => $rows, 'counts' => Newsletter::counts()], 'admin');
    }
}
