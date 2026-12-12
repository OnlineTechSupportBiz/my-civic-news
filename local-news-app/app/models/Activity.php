<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** A reader's own commenting history: which stories, in which city, most recent first. */
final class Activity
{
    public const PER_PAGE = 10;

    /** Cities this user has commented in, for the filter. */
    public static function cities(int $userId): array
    {
        $st = Db::pdo()->prepare(
            'SELECT c.slug, c.name, c.state, COUNT(DISTINCT a.id) AS stories
               FROM comments cm
               JOIN articles a ON a.id = cm.article_id
               JOIN cities c ON c.id = a.city_id
              WHERE cm.user_id = ? AND cm.status = "published"
              GROUP BY c.id
              ORDER BY c.name ASC'
        );
        $st->execute([$userId]);
        return $st->fetchAll();
    }

    /** @return array{0:string,1:array} [WHERE fragment, bound params] */
    private static function scope(int $userId, string $citySlug): array
    {
        $where = 'cm.user_id = ? AND cm.status = "published"';
        $params = [$userId];
        if ($citySlug !== '') {
            $where .= ' AND c.slug = ?';
            $params[] = $citySlug;
        }
        return [$where, $params];
    }

    public static function count(int $userId, string $citySlug = ''): int
    {
        [$where, $params] = self::scope($userId, $citySlug);
        $st = Db::pdo()->prepare(
            "SELECT COUNT(DISTINCT a.id) FROM comments cm
               JOIN articles a ON a.id = cm.article_id
               JOIN cities c ON c.id = a.city_id
              WHERE $where"
        );
        $st->execute($params);
        return (int) $st->fetchColumn();
    }

    public static function stories(int $userId, string $citySlug, int $limit, int $offset): array
    {
        [$where, $params] = self::scope($userId, $citySlug);
        $st = Db::pdo()->prepare(
            "SELECT a.id, a.slug, a.headline, c.slug AS city_slug, c.state, c.name AS city_name,
                    MAX(cm.created_at) AS last_at, COUNT(*) AS comment_count
               FROM comments cm
               JOIN articles a ON a.id = cm.article_id
               JOIN cities c ON c.id = a.city_id
              WHERE $where
              GROUP BY a.id, a.slug, a.headline, c.slug, c.state, c.name
              ORDER BY last_at DESC, a.id DESC
              LIMIT ? OFFSET ?"
        );
        $params[] = $limit;
        $params[] = $offset;
        $st->execute($params);
        return $st->fetchAll();
    }
}
