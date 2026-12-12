<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Article comments: flat with one level of replies, soft delete, instant publish. */
final class Comments
{
    public const MAX = 4000;
    public const MIN = 2;
    public const COOLDOWN = 20;

    /** UTC database timestamp rendered in the reader's zone. */
    public static function when(string $utc, ?string $cityZone = null): array
    {
        try {
            $dt = (new \DateTime($utc, new \DateTimeZone('UTC')))->setTimezone(new \DateTimeZone(Time::forViewing($cityZone)));
        } catch (\Throwable) {
            return [$utc, $utc];
        }
        return [$dt->format('c'), $dt->format('M j, Y g:ia')];
    }

    /** Top-level comments with their replies nested underneath. */
    public static function forArticle(int $articleId): array
    {
        $st = Db::pdo()->prepare(
            'SELECT c.id, c.parent_id, c.body, c.created_at, c.edited_at, c.user_id, u.name,
                    ct.timezone AS city_timezone
               FROM comments c
               JOIN users u ON u.id = c.user_id
               JOIN articles a ON a.id = c.article_id
               JOIN cities ct ON ct.id = a.city_id
              WHERE c.article_id = ? AND c.status = "published"
              ORDER BY c.created_at ASC, c.id ASC'
        );
        $st->execute([$articleId]);

        $tops = [];
        $kids = [];
        foreach ($st->fetchAll() as $row) {
            $row['id'] = (int) $row['id'];
            if ($row['parent_id'] === null) {
                $row['replies'] = [];
                $tops[$row['id']] = $row;
            } else {
                $kids[(int) $row['parent_id']][] = $row;
            }
        }
        foreach ($kids as $pid => $list) {
            if (isset($tops[$pid])) {
                $tops[$pid]['replies'] = $list;
            }
        }
        return array_values($tops);
    }

    public static function count(int $articleId): int
    {
        $st = Db::pdo()->prepare('SELECT COUNT(*) FROM comments WHERE article_id = ? AND status = "published"');
        $st->execute([$articleId]);
        return (int) $st->fetchColumn();
    }

    /** @return array{ok:bool,error?:string,id?:int} */
    public static function add(int $articleId, int $userId, ?int $parentId, string $body, string $ip): array
    {
        $body = trim(preg_replace('/\r\n?/', "\n", $body) ?? '');
        $len = mb_strlen($body);
        if ($len < self::MIN) {
            return ['ok' => false, 'error' => 'Write a little more than that.'];
        }
        if ($len > self::MAX) {
            return ['ok' => false, 'error' => 'That is over ' . self::MAX . ' characters: trim it down.'];
        }

        // replies stay one level deep: a reply to a reply attaches to its top-level parent
        if ($parentId !== null) {
            $st = Db::pdo()->prepare('SELECT id, parent_id FROM comments WHERE id = ? AND article_id = ? AND status = "published"');
            $st->execute([$parentId, $articleId]);
            $parent = $st->fetch();
            if (!$parent) {
                return ['ok' => false, 'error' => 'That comment is gone.'];
            }
            if ($parent['parent_id'] !== null) {
                $parentId = (int) $parent['parent_id'];
            }
        }

        $st = Db::pdo()->prepare(
            'SELECT COUNT(*) FROM comments WHERE user_id = ? AND created_at > (UTC_TIMESTAMP() - INTERVAL ? SECOND)'
        );
        $st->execute([$userId, self::COOLDOWN]);
        if ((int) $st->fetchColumn() > 0) {
            return ['ok' => false, 'error' => 'Give it ' . self::COOLDOWN . ' seconds between comments.'];
        }

        $st = Db::pdo()->prepare(
            'INSERT INTO comments (article_id, user_id, parent_id, body, ip) VALUES (?, ?, ?, ?, ?)'
        );
        $st->execute([$articleId, $userId, $parentId, $body, inet_pton($ip) ?: null]);
        return ['ok' => true, 'id' => (int) Db::pdo()->lastInsertId()];
    }

    /** Who may change a comment: its author or any admin. */
    public static function canTouch(array $row, array $user): bool
    {
        return (int) $row['user_id'] === (int) $user['id'] || (int) ($user['is_admin'] ?? 0) === 1;
    }

    /** @return array{ok:bool,error?:string} */
    public static function edit(int $id, array $user, string $body): array
    {
        $body = trim(preg_replace('/\r\n?/', "\n", $body) ?? '');
        $len = mb_strlen($body);
        if ($len < self::MIN) {
            return ['ok' => false, 'error' => 'Write a little more than that.'];
        }
        if ($len > self::MAX) {
            return ['ok' => false, 'error' => 'That is over ' . self::MAX . ' characters: trim it down.'];
        }
        $st = Db::pdo()->prepare('SELECT user_id, status FROM comments WHERE id = ?');
        $st->execute([$id]);
        $row = $st->fetch();
        if (!$row || $row['status'] !== 'published') {
            return ['ok' => false, 'error' => 'That comment is gone.'];
        }
        if (!self::canTouch($row, $user)) {
            return ['ok' => false, 'error' => 'Only the author can edit this.'];
        }
        Db::pdo()->prepare('UPDATE comments SET body = ?, edited_at = UTC_TIMESTAMP() WHERE id = ?')
            ->execute([$body, $id]);
        return ['ok' => true];
    }

    /** Author or admin may delete; the row is kept so the thread does not collapse. */
    public static function delete(int $id, array $user): bool
    {
        $st = Db::pdo()->prepare('SELECT user_id FROM comments WHERE id = ? AND status = "published"');
        $st->execute([$id]);
        $owner = $st->fetchColumn();
        if ($owner === false) {
            return false;
        }
        if ((int) $owner !== (int) $user['id'] && (int) ($user['is_admin'] ?? 0) !== 1) {
            return false;
        }
        Db::pdo()->prepare('UPDATE comments SET status = "deleted", body = "" WHERE id = ?')->execute([$id]);
        return true;
    }
}
