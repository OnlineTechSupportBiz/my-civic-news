<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** AdminPipelineController: what each city run produced and when it last ran. */
final class AdminPipelineController extends Controller
{
    public function index(): void
    {
        $user = Auth::requireAdmin();
        $days = isset($_GET['days']) ? (int) $_GET['days'] : 7;
        $days = in_array($days, [1, 7, 30, 90], true) ? $days : 7;

        $cities = Pipeline::cityStats($days);
        $totals = Pipeline::totals($days);
        $recent = Pipeline::recent(60);

        // split so the page can lead with what needs attention
        $stale = [];
        $quiet = [];
        foreach ($cities as $row) {
            if ((int) $row['enabled'] !== 1) {
                continue;
            }
            if ((int) $row['errors_recent'] > 0) {
                $stale[] = $row;
            } elseif ($row['last_run'] === null) {
                $quiet[] = $row;
            }
        }

        View::page('admin-pipeline', [
            'title' => 'Pipeline runs',
            'robots' => 'noindex',
        ], [
            'user' => $user,
            'days' => $days,
            'cities' => $cities,
            'totals' => $totals,
            'recent' => $recent,
            'flagged' => $stale,
            'never_run' => $quiet,
        ], 'admin');
    }
}
