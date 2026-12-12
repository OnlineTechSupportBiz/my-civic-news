<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/**
 * Timezone bridge. Instants are stored UTC; they are rendered in the reader's own
 * zone, falling back to the source document's zone (the city row) when nobody is
 * signed in. Wall-clock dates from a document never shift: a hearing filed as
 * 2026-11-04 stays 4 November whatever the reader's offset.
 */
final class Time
{
    /** US zones we offer. Values are IANA names; keys are stable form values. */
    public const ZONES = [
        'America/New_York' => 'Eastern: New York, Atlanta, Miami',
        'America/Chicago' => 'Central: Chicago, Dallas, Houston',
        'America/Denver' => 'Mountain: Denver, Salt Lake City',
        'America/Phoenix' => 'Arizona: Phoenix, Tucson (no daylight saving)',
        'America/Los_Angeles' => 'Pacific: Los Angeles, Seattle, San Francisco',
        'America/Anchorage' => 'Alaska: Anchorage',
        'Pacific/Honolulu' => 'Hawaii: Honolulu',
        'UTC' => 'UTC',
    ];

    /** Where things land when neither a reader nor a city zone is known. */
    public const DEFAULT = 'UTC';

    private static ?string $preference = null;
    private static bool $loaded = false;

    public static function valid(?string $zone): bool
    {
        return $zone !== null && isset(self::ZONES[$zone]);
    }

    /** The signed-in reader's choice, if any. Read once per request. */
    public static function preference(): ?string
    {
        if (!self::$loaded) {
            self::$loaded = true;
            $user = Auth::user();
            $zone = $user['timezone'] ?? null;
            self::$preference = self::valid($zone) ? $zone : null;
        }
        return self::$preference;
    }

    /** Reader zone, else the passed city zone (source document), else UTC. */
    public static function forViewing(?string $cityZone = null): string
    {
        return self::preference() ?? (self::valid($cityZone) ? $cityZone : self::DEFAULT);
    }

    /** A UTC instant as a readable date in the viewing zone. */
    public static function instant(?string $utc, ?string $cityZone = null, string $format = 'F j, Y'): string
    {
        if ($utc === null || $utc === '') {
            return '';
        }
        try {
            $dt = new \DateTime($utc, new \DateTimeZone('UTC'));
        } catch (\Throwable) {
            return '';
        }
        $dt->setTimezone(new \DateTimeZone(self::forViewing($cityZone)));
        return $dt->format($format);
    }

    /** A wall-clock date (Y-m-d from a document): formatted as written, never shifted. */
    public static function wallDate(?string $ymd, ?string $cityZone = null, string $format = 'F j, Y'): string
    {
        if ($ymd === null || $ymd === '') {
            return '';
        }
        $day = substr($ymd, 0, 10);
        $dt = \DateTime::createFromFormat('!Y-m-d', $day, new \DateTimeZone(self::forViewing($cityZone)));
        return $dt instanceof \DateTime ? $dt->format($format) : '';
    }

    /** ISO instant in the viewing zone, for <time datetime>. */
    public static function iso(?string $utc, ?string $cityZone = null): string
    {
        return self::instant($utc, $cityZone, 'c');
    }
}
