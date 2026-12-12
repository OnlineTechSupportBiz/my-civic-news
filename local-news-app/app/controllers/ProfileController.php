<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** ProfileController: the signed-in reader's own account page and activity. */
final class ProfileController extends Controller
{
    public function index(): void
    {
        $user = $this->signedIn();

        View::page('profile', [
            'title' => 'Your profile',
            'description' => 'Your account details and sign-out.',
            'canonical' => Config::siteUrl() . '/profile',
            'robots' => 'noindex',
        ], [
            'user' => $user,
            'memberSince' => Comments::when((string) $user['created_at'])[1],
            'commentedCount' => Activity::count((int) $user['id']),
            'zones' => Time::ZONES,
            'saved' => $this->query('saved') === '1',
            'error' => $this->query('error') === 'tz',
        ], '/profile');
    }

    /** Save the reader's display timezone. Nothing else about the account changes. */
    public function save(): void
    {
        $user = $this->signedIn();
        Csrf::check();

        $zone = (string) $this->post('timezone');
        if ($zone !== '' && !Time::valid($zone)) {
            $this->redirect('/profile?error=tz');
            return;
        }

        $st = Db::pdo()->prepare('UPDATE users SET timezone = ? WHERE id = ?');
        $st->execute([$zone !== '' ? $zone : null, (int) $user['id']]);

        $this->redirect('/profile?saved=1');
    }

    /** Stories this reader has commented on, newest first, filterable by city. */
    public function comments(): void
    {
        $user = $this->signedIn();
        $id = (int) $user['id'];

        $city = (string) preg_replace('/[^a-z0-9-]/', '', strtolower($this->query('city')));
        $total = Activity::count($id, $city);
        $pages = max(1, (int) ceil($total / Activity::PER_PAGE));
        $page = max(1, min($pages, (int) ($this->query('page') ?: 1)));
        $rows = Activity::stories($id, $city, Activity::PER_PAGE, ($page - 1) * Activity::PER_PAGE);

        View::page('profile-comments', [
            'title' => 'Stories you commented on',
            'description' => 'Your commenting history by city.',
            'canonical' => Config::siteUrl() . '/profile/comments',
            'robots' => 'noindex',
        ], [
            'user' => $user,
            'rows' => $rows,
            'cities' => Activity::cities($id),
            'city' => $city,
            'total' => $total,
            'page' => $page,
            'pages' => $pages,
        ], '/profile');
    }

    private function signedIn(): array
    {
        $user = Auth::user();
        if ($user === null) {
            // literal path; the request URI is encoded into the query and re-validated by
            // Security::safeRedirect() when the login handler consumes it
            $this->redirect('/login?next=' . urlencode($_SERVER['REQUEST_URI'] ?? '/profile')); // nosemgrep: php.symfony.security.audit.symfony-non-literal-redirect.symfony-non-literal-redirect
            exit;
        }
        return $user;
    }
}
