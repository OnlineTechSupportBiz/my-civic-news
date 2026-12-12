<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/**
 * AdminArticlesController: the review queue.
 *
 * Every article, whatever its status, with its city, meeting date and source
 * documents, so a bad date or a wrong document is caught before the story stays
 * live. Status and date are edited per row; delete removes the row outright.
 */
final class AdminArticlesController extends Controller
{
    public function index(): void
    {
        $user = Auth::requireAdmin();

        $status = $this->query('status');
        if ($status !== '' && !in_array($status, AdminArticles::STATUSES, true)) {
            $status = '';
        }
        $city = preg_replace('/[^a-z0-9-]/', '', strtolower($this->query('city'))) ?? '';
        $q = mb_substr($this->query('q'), 0, 120);

        $page = max(1, (int) $this->query('page', '1'));
        try {
            $result = AdminArticles::list($page, $status, $city, $q);
            $counts = AdminArticles::statusCounts();
            $cities = AdminArticles::cities();
        } catch (\Throwable $e) {
            error_log('admin articles: ' . $e->getMessage());
            $result = ['rows' => [], 'total' => 0];
            $counts = array_fill_keys(AdminArticles::STATUSES, 0);
            $cities = [];
        }

        $pages = max(1, (int) ceil($result['total'] / AdminArticles::PER_PAGE));
        if ($page > $pages) {
            $page = $pages;
        }

        // sources for the rows on this page, so the document can be opened and checked
        $sources = [];
        foreach ($result['rows'] as $row) {
            try {
                $sources[(int) $row['id']] = Articles::urls((int) $row['id']);
            } catch (\Throwable $e) {
                $sources[(int) $row['id']] = [];
            }
        }

        View::page('admin-articles', [
            'title' => 'Articles',
            'robots' => 'noindex',
            'canonical' => '/admin/articles',
        ], [
            'user' => $user,
            'rows' => $result['rows'],
            'total' => $result['total'],
            'page' => $page,
            'pages' => $pages,
            'status' => $status,
            'city' => $city,
            'q' => $q,
            'counts' => $counts,
            'cities' => $cities,
            'sources' => $sources,
            'done' => $this->query('done'),
        ], 'admin');
    }

    public function save(int $id): void
    {
        Auth::requireAdmin();
        Csrf::check();

        $row = AdminArticles::find($id);
        if ($row === null) {
            $this->notFound();
            return;
        }

        $status = $this->post('status');
        $date = $this->post('meeting_date');
        $done = [];

        if ($status !== '' && $status !== $row['status'] && AdminArticles::setStatus($id, $status)) {
            $done[] = 'status';
            if ($status !== 'published') {
                AdminArticles::purgeCache((string) $row['slug']);
            }
        }
        if (preg_match('/^\d{4}-\d{2}-\d{2}$/', $date) === 1
            && $date !== (string) $row['meeting_date']
            && AdminArticles::setMeetingDate($id, $date)) {
            $done[] = 'date';
        }
        // any edit changes the rendered page
        AdminArticles::purgeCache((string) $row['slug']);

        $this->redirect($this->returnUrl($done ? ['done' => implode(',', $done)] : []));
    }

    public function delete(int $id): void
    {
        Auth::requireAdmin();
        Csrf::check();

        $row = AdminArticles::find($id);
        if ($row === null) {
            $this->notFound();
            return;
        }
        AdminArticles::purgeCache((string) $row['slug']);
        AdminArticles::delete($id);
        $this->redirect($this->returnUrl(['done' => 'deleted']));
    }

    /** Filters the row came from, so a save does not drop the admin back on page 1. */
    private function returnUrl(array $extra): string
    {
        $args = [];
        foreach (['status', 'city', 'q', 'page'] as $key) {
            $value = $this->post('back_' . $key);
            if ($value !== '') {
                $args[$key] = $value;
            }
        }
        $args += $extra;
        return '/admin/articles' . ($args ? '?' . http_build_query($args) : '');
    }
}
