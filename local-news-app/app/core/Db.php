<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

use PDO;

final class Db
{
    private static ?PDO $pdo = null;

    public static function pdo(): PDO
    {
        if (self::$pdo instanceof PDO) {
            return self::$pdo;
        }
        $dsn = 'mysql:host=' . Config::dbHost() . ';port=' . Config::dbPort()
            . ';dbname=' . Config::dbName() . ';charset=utf8mb4';
        // session in UTC: PHP runs in UTC, the server clock is local, so
        // CURRENT_TIMESTAMP and strtotime() would otherwise disagree by hours
        $initCommand = defined('Pdo\Mysql::ATTR_INIT_COMMAND')
            ? constant('Pdo\Mysql::ATTR_INIT_COMMAND')   // PHP 8.5+
            : PDO::MYSQL_ATTR_INIT_COMMAND;
        self::$pdo = new PDO($dsn, Config::dbUser(), Config::dbPass(), [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES => false,
            $initCommand => "SET time_zone = '+00:00'",
        ]);
        return self::$pdo;
    }
}
