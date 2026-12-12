<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/**
 * Per-IP counters for the unauthenticated forms (login, register, forgot,
 * subscribe). A DB row per attempt beats a file because the front end may run
 * behind more than one worker.
 */
final class Throttle
{
    /** Count this attempt; returns true when the caller is already over budget. */
    public static function over(string $bucket, int $max, int $windowSec): bool
    {
        $ip = self::ip();
        if ($ip === '') {
            return false;
        }
        $pdo = Db::pdo();
        try {
            $st = $pdo->prepare(
                'SELECT COUNT(*) FROM throttle_hits WHERE bucket = ? AND ip = ? AND created_at > UTC_TIMESTAMP() - INTERVAL ? SECOND'
            );
            $st->execute([$bucket, $ip, $windowSec]);
            $hits = (int) $st->fetchColumn();
            // housekeeping rides along, one small delete per call
            $pdo->prepare('DELETE FROM throttle_hits WHERE created_at < UTC_TIMESTAMP() - INTERVAL 1 DAY')->execute();
            if ($hits >= $max) {
                return true;
            }
            $pdo->prepare('INSERT INTO throttle_hits (bucket,ip) VALUES (?,?)')->execute([$bucket, $ip]);
            return false;
        } catch (\Throwable $e) {
            return false; // never block a form on bookkeeping
        }
    }

    /**
     * Seconds until the caller has room again: the moment enough of their windowed hits
     * age out to get back under $max. 0 when they are already under budget.
     */
    public static function retryAfter(string $bucket, int $max, int $windowSec): int
    {
        $ip = self::ip();
        if ($ip === '') {
            return 0;
        }
        try {
            $st = Db::pdo()->prepare(
                'SELECT created_at FROM throttle_hits WHERE bucket = ? AND ip = ?'
                . ' AND created_at > UTC_TIMESTAMP() - INTERVAL ? SECOND ORDER BY created_at'
            );
            $st->execute([$bucket, $ip, $windowSec]);
            $times = $st->fetchAll(\PDO::FETCH_COLUMN);
            $n = count($times);
            if ($n < $max + 1) {
                return 0;
            }
            // the (n - max)th oldest hit frees one slot when it ages out
            $oldest = strtotime((string) $times[$n - $max - 1] . ' UTC');
            return max(1, min($windowSec, $oldest + $windowSec - time()));
        } catch (\Throwable $e) {
            return 1;
        }
    }

    private static function ip(): string
    {
        $ip = Security::clientIp();
        $bin = $ip === '' ? '' : (string) inet_pton($ip);
        // 16 bytes max: IPv4 maps into the v6 space in this column
        return $bin;
    }
}
