<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Pipeline repository: what the cron runs did, per city. Reads only. */
final class Pipeline
{
    /** Per-city rollup: last run, volume, errors, article output. */
    public static function cityStats(int $days = 7): array
    {
        $days = max(1, min($days, 90));
        $sql = 'SELECT c.id, c.slug, c.name, c.county, c.enabled,
                       (SELECT MAX(pr.started_at) FROM pipeline_runs pr WHERE pr.city_id = c.id) AS last_run,
                       (SELECT COUNT(*) FROM pipeline_runs pr WHERE pr.city_id = c.id
                          AND pr.started_at >= (UTC_TIMESTAMP() - INTERVAL :d1 DAY)) AS runs_recent,
                       (SELECT COUNT(*) FROM pipeline_runs pr WHERE pr.city_id = c.id AND pr.status = \'error\'
                          AND pr.stage <> \'check\'
                          AND pr.started_at >= (UTC_TIMESTAMP() - INTERVAL :d2 DAY)) AS errors_recent,
                       (SELECT pr.stage FROM pipeline_runs pr WHERE pr.city_id = c.id
                          ORDER BY pr.started_at DESC, pr.id DESC LIMIT 1) AS last_stage,
                       (SELECT pr.error FROM pipeline_runs pr WHERE pr.city_id = c.id AND pr.status = \'error\'
                          AND pr.stage <> \'check\' AND pr.error IS NOT NULL AND pr.error <> \'\'
                          ORDER BY pr.started_at DESC, pr.id DESC LIMIT 1) AS last_error,
                       (SELECT COUNT(*) FROM articles a WHERE a.city_id = c.id) AS articles,
                       (SELECT COUNT(*) FROM articles a WHERE a.city_id = c.id
                          AND a.published_at >= (UTC_TIMESTAMP() - INTERVAL :d3 DAY)) AS articles_recent,
                       (SELECT MAX(a.meeting_date) FROM articles a WHERE a.city_id = c.id) AS last_meeting,
                       (SELECT MAX(a.published_at) FROM articles a WHERE a.city_id = c.id) AS last_published
                  FROM cities c
              ORDER BY c.name';
        $st = Db::pdo()->prepare($sql);
        $st->execute([':d1' => $days, ':d2' => $days, ':d3' => $days]);
        return $st->fetchAll();
    }

    /** Roll-up for the header cards. */
    public static function totals(int $days = 7): array
    {
        $days = max(1, min($days, 90));
        $st = Db::pdo()->prepare('SELECT
                (SELECT COUNT(*) FROM cities WHERE enabled = 1) AS cities_enabled,
                (SELECT COUNT(*) FROM cities) AS cities_total,
                (SELECT COUNT(*) FROM pipeline_runs
                   WHERE started_at >= (UTC_TIMESTAMP() - INTERVAL :d1 DAY)) AS runs_recent,
                (SELECT COUNT(*) FROM pipeline_runs WHERE status = \'error\' AND stage <> \'check\'
                   AND started_at >= (UTC_TIMESTAMP() - INTERVAL :d2 DAY)) AS errors_recent,
                (SELECT MAX(started_at) FROM pipeline_runs) AS last_run,
                (SELECT COUNT(*) FROM articles) AS articles,
                (SELECT COUNT(*) FROM articles
                   WHERE published_at >= (UTC_TIMESTAMP() - INTERVAL :d3 DAY)) AS articles_recent');
        $st->execute([':d1' => $days, ':d2' => $days, ':d3' => $days]);
        return $st->fetchAll()[0] ?? [];
    }

    /** Most recent runs, newest first. */
    public static function recent(int $limit = 60): array
    {
        $limit = max(1, min($limit, 200));
        $st = Db::pdo()->prepare('SELECT pr.id, pr.stage, pr.status, pr.error, pr.started_at, pr.finished_at,
                                         c.name AS city_name, c.slug AS city_slug
                                    FROM pipeline_runs pr
                                    LEFT JOIN cities c ON c.id = pr.city_id
                                ORDER BY pr.started_at DESC, pr.id DESC
                                   LIMIT ' . $limit);
        $st->execute();
        return $st->fetchAll();
    }
}
