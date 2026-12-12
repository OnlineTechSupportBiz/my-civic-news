<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Newsletter subscribers, drafts and delivery. */
final class Newsletter
{
    /* ---------- subscribers ---------- */

    /**
     * Tokens live in the database as sha256 only, so a dump yields no usable
     * links. The raw value exists in the mail we send and nowhere else.
     */
    private static function hash(string $token): string
    {
        return hash('sha256', $token);
    }

    /** New raw token for a row, old link stops working. */
    public static function rotateToken(int $id): string
    {
        $token = bin2hex(random_bytes(32));
        Db::pdo()->prepare('UPDATE newsletter_subscribers SET token_hash=? WHERE id=?')
            ->execute([self::hash($token), $id]);
        return $token;
    }

    public static function subscribe(string $email, ?string $ip = null): array
    {
        $email = strtolower(trim($email));
        $pdo = Db::pdo();
        $st = $pdo->prepare('SELECT id,email,status FROM newsletter_subscribers WHERE email=?');
        $st->execute([$email]);
        $row = $st->fetch();

        if ($row) {
            if ($row['status'] === 'unsubscribed') {
                $pdo->prepare("UPDATE newsletter_subscribers SET status='pending', unsubscribed_at=NULL WHERE id=?")
                    ->execute([$row['id']]);
            }
            return $row + ['fresh' => false, 'token' => self::rotateToken((int) $row['id'])];
        }

        $token = bin2hex(random_bytes(32));
        $pdo->prepare('INSERT INTO newsletter_subscribers (email,token_hash,status,ip) VALUES (?,?,?,?)')
            ->execute([$email, self::hash($token), 'pending', $ip]);
        return ['id' => (int) $pdo->lastInsertId(), 'email' => $email, 'token' => $token, 'status' => 'pending', 'fresh' => true];
    }

    public static function confirm(string $token): ?array
    {
        $pdo = Db::pdo();
        $st = $pdo->prepare('SELECT id,email FROM newsletter_subscribers WHERE token_hash=?');
        $st->execute([self::hash($token)]);
        $row = $st->fetch();
        if (!$row) {
            return null;
        }
        $pdo->prepare("UPDATE newsletter_subscribers SET status='confirmed', confirmed_at=COALESCE(confirmed_at, NOW()) WHERE id=?")
            ->execute([$row['id']]);
        return $row;
    }

    public static function unsubscribe(string $token): ?array
    {
        $pdo = Db::pdo();
        $st = $pdo->prepare('SELECT id,email FROM newsletter_subscribers WHERE token_hash=?');
        $st->execute([self::hash($token)]);
        $row = $st->fetch();
        if (!$row) {
            return null;
        }
        $pdo->prepare("UPDATE newsletter_subscribers SET status='unsubscribed', unsubscribed_at=NOW() WHERE id=?")
            ->execute([$row['id']]);
        return $row;
    }

    public static function confirmedCount(): int
    {
        return (int) Db::pdo()->query("SELECT COUNT(*) FROM newsletter_subscribers WHERE status='confirmed'")->fetchColumn();
    }

    public static function counts(): array
    {
        $out = ['pending' => 0, 'confirmed' => 0, 'unsubscribed' => 0];
        foreach (Db::pdo()->query('SELECT status, COUNT(*) c FROM newsletter_subscribers GROUP BY status') as $r) {
            $out[$r['status']] = (int) $r['c'];
        }
        return $out;
    }

    /** Accounts that can be mailed one at a time (registered users, not subscribers). */
    public static function accounts(): array
    {
        return Db::pdo()->query('SELECT id,email,name FROM users ORDER BY name LIMIT 500')->fetchAll();
    }

    public static function account(int $id): ?array
    {
        $st = Db::pdo()->prepare('SELECT id,email,name FROM users WHERE id=?');
        $st->execute([$id]);
        return $st->fetch() ?: null;
    }

    /* ---------- drafts ---------- */

    public static function all(): array
    {
        return Db::pdo()->query('SELECT * FROM newsletters ORDER BY updated_at DESC LIMIT 100')->fetchAll();
    }

    public static function find(int $id): ?array
    {
        $st = Db::pdo()->prepare('SELECT * FROM newsletters WHERE id=?');
        $st->execute([$id]);
        return $st->fetch() ?: null;
    }

    public static function create(array $data): int
    {
        $pdo = Db::pdo();
        $pdo->prepare('INSERT INTO newsletters (subject,preheader,body_md,status,source) VALUES (?,?,?,?,?)')
            ->execute([
                mb_substr((string) ($data['subject'] ?? ''), 0, 200),
                mb_substr((string) ($data['preheader'] ?? ''), 0, 140),
                (string) ($data['body_md'] ?? ''),
                'draft',
                ($data['source'] ?? 'manual') === 'llm' ? 'llm' : 'manual',
            ]);
        return (int) $pdo->lastInsertId();
    }

    public static function save(int $id, array $data): void
    {
        Db::pdo()->prepare('UPDATE newsletters SET subject=?, preheader=?, body_md=? WHERE id=? AND status=\'draft\'')
            ->execute([
                mb_substr((string) ($data['subject'] ?? ''), 0, 200),
                mb_substr((string) ($data['preheader'] ?? ''), 0, 140),
                (string) ($data['body_md'] ?? ''),
                $id,
            ]);
    }

    public static function delete(int $id): void
    {
        Db::pdo()->prepare("DELETE FROM newsletters WHERE id=? AND status='draft'")->execute([$id]);
    }

    /* ---------- delivery ---------- */

    /**
     * Mail one newsletter to every confirmed subscriber.
     * @return array{sent:int,failed:int,total:int}
     */
    public static function send(int $id, int $limitPerRun = 400): array
    {
        $n = self::find($id);
        if (!$n || $n['status'] !== 'draft') {
            return ['sent' => 0, 'failed' => 0, 'total' => 0];
        }

        $pdo = Db::pdo();
        $st = $pdo->prepare('SELECT s.id,s.email FROM newsletter_subscribers s
            WHERE s.status=\'confirmed\'
              AND NOT EXISTS (SELECT 1 FROM newsletter_sends x WHERE x.newsletter_id=? AND x.subscriber_id=s.id)
            ORDER BY s.id LIMIT ' . max(1, $limitPerRun));
        $st->execute([$id]);
        $people = $st->fetchAll();

        $sent = 0;
        $failed = 0;
        $mark = $pdo->prepare('INSERT IGNORE INTO newsletter_sends (newsletter_id,subscriber_id) VALUES (?,?)');

        foreach ($people as $p) {
            $unsub = Config::siteUrl() . '/unsubscribe?token=' . self::rotateToken((int) $p['id']);
            $tpl = Template::mail('newsletter', [
                'subject' => $n['subject'],
                'preheader' => $n['preheader'],
                'bodyMd' => $n['body_md'],
                'unsubscribe' => $unsub,
            ]);

            $headers = [
                'List-Unsubscribe' => '<' . $unsub . '>, <mailto:' . Config::mailFrom() . '?subject=unsubscribe>',
                'List-Unsubscribe-Post' => 'List-Unsubscribe=One-Click',
                'List-Id' => '<newsletter.' . parse_url(Config::siteUrl(), PHP_URL_HOST) . '>',
                'Precedence' => 'bulk',
            ];

            if (Mailer::send($p['email'], $tpl['subject'], $tpl['text'], $tpl['html'], $headers)) {
                $mark->execute([$id, $p['id']]);
                $sent++;
            } else {
                $failed++;
            }
            usleep(120000);
        }

        $pending = (int) $pdo->query("SELECT COUNT(*) FROM newsletter_subscribers s WHERE s.status='confirmed'
            AND NOT EXISTS (SELECT 1 FROM newsletter_sends x WHERE x.newsletter_id=" . $id . ' AND x.subscriber_id=s.id)')
            ->fetchColumn();

        if ($pending === 0 && $sent > 0) {
            $pdo->prepare("UPDATE newsletters SET status='sent', sent_at=NOW(), sent_count=sent_count+? WHERE id=?")
                ->execute([$sent, $id]);
        } else {
            $pdo->prepare('UPDATE newsletters SET sent_count=sent_count+? WHERE id=?')->execute([$sent, $id]);
        }


        return ['sent' => $sent, 'failed' => $failed, 'total' => count($people)];
    }

    /**
     * Mail an existing newsletter to registered accounts: one account, or every
     * account when $userId is null. Independent of status and of newsletter_sends,
     * so a resend never disturbs the subscriber run. Marketing mail, so an address
     * that unsubscribed is skipped unless $force asks for it anyway.
     * @return array{sent:int,failed:int,skipped:int,total:int}
     */
    public static function resendToAccounts(int $id, ?int $userId = null, bool $force = false): array
    {
        $n = self::find($id);
        if (!$n || trim((string) $n['body_md']) === '') {
            return ['sent' => 0, 'failed' => 0, 'skipped' => 0, 'total' => 0];
        }

        $pdo = Db::pdo();
        if ($userId === null) {
            $st = $pdo->prepare('SELECT id,email,name FROM users ORDER BY id');
            $st->execute();
        } else {
            $st = $pdo->prepare('SELECT id,email,name FROM users WHERE id=?');
            $st->execute([$userId]);
        }
        $people = $st->fetchAll();
        if (!$people) {
            return ['sent' => 0, 'failed' => 0, 'skipped' => 0, 'total' => 0];
        }

        $sub = $pdo->prepare('SELECT id,status FROM newsletter_subscribers WHERE email=?');
        $newSub = $pdo->prepare("INSERT INTO newsletter_subscribers (email,token_hash,status,confirmed_at) VALUES (?,?, 'confirmed', UTC_TIMESTAMP())");

        $sent = 0;
        $failed = 0;
        $skipped = 0;
        foreach ($people as $p) {
            // An account is owed a working one-click link too, so every recipient gets a
            // subscriber row: reused when the address already has one (any status), created
            // confirmed when it has none, since holding the account already proves the address.
            $sub->execute([$p['email']]);
            $subRow = $sub->fetch() ?: null;
            if (!$force && ($subRow['status'] ?? '') === 'unsubscribed') {
                $skipped++;
                continue;
            }
            $subId = (int) ($subRow['id'] ?? 0);
            if ($subId === 0) {
                $newSub->execute([$p['email'], self::hash(bin2hex(random_bytes(32)))]);
                $subId = (int) $pdo->lastInsertId();
            }

            $unsub = Config::siteUrl() . '/unsubscribe?token=' . self::rotateToken($subId);
            $tpl = Template::mail('newsletter', [
                'subject' => $n['subject'],
                'preheader' => $n['preheader'],
                'bodyMd' => $n['body_md'],
                'unsubscribe' => $unsub,
                'name' => (string) $p['name'],
            ]);

            $headers = [
                'Precedence' => 'bulk',
                'List-Unsubscribe' => '<' . $unsub . '>, <mailto:' . Config::mailFrom() . '?subject=unsubscribe>',
                'List-Unsubscribe-Post' => 'List-Unsubscribe=One-Click',
            ];

            if (Mailer::send($p['email'], $tpl['subject'], $tpl['text'], $tpl['html'], $headers)) {
                $sent++;
            } else {
                $failed++;
            }
            usleep(120000);
        }

        $pdo->prepare('UPDATE newsletters SET sent_count=sent_count+? WHERE id=?')->execute([$sent, $id]);

        return ['sent' => $sent, 'failed' => $failed, 'skipped' => $skipped, 'total' => count($people)];
    }
}
