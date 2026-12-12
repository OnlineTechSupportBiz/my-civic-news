<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/**
 * AdminArticles: every article whatever its status, for the editorial queue.
 *
 * Public listing models hide anything not published, so the review list needs its
 * own queries: status filters, city filter, headline search, and the writes that
 * flip a status, correct a meeting date or delete a row.
 */
final class AdminArticles
{
    public const PER_PAGE = 25;

    public const STATUSES = ['needs_review', 'approved', 'published', 'rejected', 'failed_check'];

    private const JOIN = 'SELECT a.id, a.slug, a.headline, a.status, a.meeting_date, a.created_at,
                                 a.published_at, a.views, a.check_notes, a.article_type,
                                 c.name AS city_name, c.slug AS city_slug, c.state AS state
                          FROM articles a JOIN cities c ON c.id = a.city_id';

    /** @return array{rows: list<array>, total: int} */
    public static function list(int $page, string $status, string $city, string $q): array
    {
        $page = max(1, min($page, 10000));
        $where = [];
        $params = [];

        if (in_array($status, self::STATUSES, true)) {
            $where[] = 'a.status = ?';
            $params[] = $status;
        }
        if ($city !== '') {
            $where[] = 'c.slug = ?';
            $params[] = $city;
        }
        if ($q !== '') {
            $where[] = 'a.headline LIKE ?';
            $params[] = '%' . $q . '%';
        }
        $w = $where ? ' WHERE ' . implode(' AND ', $where) : '';
        $offset = ($page - 1) * self::PER_PAGE;

        $st = Db::pdo()->prepare(self::JOIN . $w
            . ' ORDER BY a.created_at DESC, a.id DESC LIMIT ' . self::PER_PAGE . ' OFFSET ' . $offset);
        $st->execute($params);
        $rows = $st->fetchAll();

        $st2 = Db::pdo()->prepare('SELECT COUNT(*) FROM articles a JOIN cities c ON c.id = a.city_id' . $w);
        $st2->execute($params);

        return ['rows' => $rows, 'total' => (int) $st2->fetchColumn()];
    }

    public static function find(int $id): ?array
    {
        $st = Db::pdo()->prepare(self::JOIN . ' WHERE a.id = ?');
        $st->execute([$id]);
        return $st->fetch() ?: null;
    }

    /** @return array<string,int> status => count */
    public static function statusCounts(): array
    {
        $out = array_fill_keys(self::STATUSES, 0);
        foreach (Db::pdo()->query('SELECT status, COUNT(*) AS n FROM articles GROUP BY status') as $row) {
            $out[(string) $row['status']] = (int) $row['n'];
        }
        return $out;
    }

    /** @return list<array{slug: string, name: string, state: string}> */
    public static function cities(): array
    {
        return Db::pdo()->query('SELECT slug, name, state FROM cities ORDER BY state, name')->fetchAll();
    }

    public static function setStatus(int $id, string $status): bool
    {
        if (!in_array($status, self::STATUSES, true)) {
            return false;
        }
        // published_at is the sort key the public pages use, so stamp it the first time a
        // story goes live and keep it when it comes back
        $sql = $status === 'published'
            ? 'UPDATE articles SET status = ?, published_at = COALESCE(published_at, UTC_TIMESTAMP()) WHERE id = ?'
            : 'UPDATE articles SET status = ? WHERE id = ?';
        $st = Db::pdo()->prepare($sql);
        $st->execute([$status, $id]);
        return $st->rowCount() > 0;
    }

    /** A meeting date the pipeline read wrong is corrected here; the slug keeps its own date. */
    public static function setMeetingDate(int $id, string $ymd): bool
    {
        $st = Db::pdo()->prepare('UPDATE articles SET meeting_date = ? WHERE id = ?');
        $st->execute([$ymd, $id]);
        return $st->rowCount() > 0;
    }

    public static function delete(int $id): bool
    {
        $pdo = Db::pdo();
        $pdo->beginTransaction();
        try {
            self::forgetProcessed($pdo, $id);
            // source_urls is RESTRICT, comments cascades
            $pdo->prepare('DELETE FROM source_urls WHERE article_id = ?')->execute([$id]);
            $st = $pdo->prepare('DELETE FROM articles WHERE id = ?');
            $st->execute([$id]);
            $pdo->commit();
        } catch (\Throwable $e) {
            $pdo->rollBack();
            throw $e;
        }
        return $st->rowCount() > 0;
    }

    /**
     * Deleting a story also drops its document from the pipeline's processed set, so a run
     * whose lookback still covers the meeting date drafts it again. That is the point of
     * deleting: throw the article away, keep the option of a redraft once an adapter is
     * fixed. The member format is Python's hex(int), same as hash_source(): 0x + lowercase.
     */
    private static function forgetProcessed(\PDO $pdo, int $id): void
    {
        $st = $pdo->prepare('SELECT source_hash FROM articles WHERE id = ?');
        $st->execute([$id]);
        $hash = $st->fetchColumn();
        if ($hash === false || $hash === null || $hash === '') {
            return;
        }
        try {
            $pdo->prepare("DELETE FROM pipeline_cache_set WHERE k = 'local_news:processed_hashes' AND m = ?")
                ->execute(['0x' . dechex((int) $hash)]);
        } catch (\Throwable $e) {
            // cache table is optional; deleting the article still has to succeed
        }
    }

    /** A cached render keeps serving a story that was just unpublished or deleted. */
    public static function purgeCache(string $slug): void
    {
        $slug = preg_replace('/[^a-z0-9-]/', '', strtolower($slug));
        if ($slug === '') {
            return;
        }
        foreach (glob(Config::cacheDir() . $slug . '-v*.html') ?: [] as $file) {
            @unlink($file); // nosemgrep: php.lang.security.unlink-use.unlink-use
        }
    }
}
