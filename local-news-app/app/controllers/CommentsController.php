<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** CommentsController: route comments. */
final class CommentsController extends Controller
{
    public function index(string $slug): void
    {
        // HTML fragment fetched by the article page: comments plus the form.
        $article = Articles::get((string) $slug);
        if (!$article) {
            http_response_code(404);
            echo '<p class="fine">Comments unavailable.</p>';
            return;
        }

        header('Cache-Control: no-store');
        View::partial('comments', [
            'article' => $article,
            'list' => Comments::forArticle((int) $article['id']),
            'count' => Comments::count((int) $article['id']),
            'user' => Auth::user(),
        ]);
    }

    public function create(): void
    {
        $user = Auth::user();
        if (!$user) {
            $this->json(['ok' => false, 'error' => 'Sign in to comment.', 'login' => '/login'], 401);
            return;
        }

        if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST') {
            $this->json(['ok' => false, 'error' => 'POST only.'], 405);
            return;
        }

        $sent = (string) ($_POST['csrf'] ?? '');
        if ($sent === '' || !hash_equals((string) ($_SESSION['csrf'] ?? ''), $sent)) {
            $this->json(['ok' => false, 'error' => 'That form went stale. Reload the page.'], 419);
            return;
        }

        if (Throttle::over('comment', 12, 300)) {
            $this->json(['ok' => false, 'error' => 'You are commenting fast. Wait a minute.'], 429);
            return;
        }

        // honeypot: real people leave this empty
        if (trim((string) ($_POST['website'] ?? '')) !== '') {
            $this->json(['ok' => true, 'id' => 0]);
            return;
        }

        $articleId = (int) ($_POST['article_id'] ?? 0);
        $slug = (string) ($_POST['slug'] ?? '');
        $parentId = ($_POST['parent_id'] ?? '') === '' ? null : (int) $_POST['parent_id'];

        if (!Articles::get($slug)) {
            $this->json(['ok' => false, 'error' => 'Unknown article.'], 404);
            return;
        }

        $res = Comments::add($articleId, (int) $user['id'], $parentId, (string) ($_POST['body'] ?? ''), Security::clientIp());
        if (!$res['ok']) {
            $this->json(['ok' => false, 'error' => $res['error']], 422);
            return;
        }

        $this->json(['ok' => true, 'id' => $res['id']]);
    }

    public function edit(int $id): void
    {
        if (Throttle::over('comment-edit', 30, 300)) {
            $this->json(['ok' => false, 'error' => 'Slow down a moment.'], 429);
            return;
        }

        $user = Auth::user();
        if (!$user) {
            $this->json(['ok' => false, 'error' => 'Sign in first.'], 401);
            return;
        }
        if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST') {
            $this->json(['ok' => false, 'error' => 'POST only.'], 405);
            return;
        }
        $sent = (string) ($_POST['csrf'] ?? '');
        if ($sent === '' || !hash_equals((string) ($_SESSION['csrf'] ?? ''), $sent)) {
            $this->json(['ok' => false, 'error' => 'That form went stale. Reload the page.'], 419);
            return;
        }

        $res = Comments::edit((int) $id, $user, (string) ($_POST['body'] ?? ''));
        if (!$res['ok']) {
            $this->json(['ok' => false, 'error' => $res['error']], 422);
            return;
        }
        $this->json(['ok' => true]);
    }

    public function delete(int $id): void
    {

        $user = Auth::user();
        if (!$user) {
            $this->json(['ok' => false, 'error' => 'Sign in first.'], 401);
            return;
        }
        if (($_SERVER['REQUEST_METHOD'] ?? 'GET') !== 'POST') {
            $this->json(['ok' => false, 'error' => 'POST only.'], 405);
            return;
        }
        $sent = (string) ($_POST['csrf'] ?? '');
        if ($sent === '' || !hash_equals((string) ($_SESSION['csrf'] ?? ''), $sent)) {
            $this->json(['ok' => false, 'error' => 'That form went stale. Reload the page.'], 419);
            return;
        }

        $ok = Comments::delete((int) $id, $user);
        http_response_code($ok ? 200 : 403);
        $this->json(['ok' => $ok]);
    }
}