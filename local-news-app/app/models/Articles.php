<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Article + city repository. All reads are prepared statements. */
final class Articles
{
    private const JOIN = 'SELECT a.*, c.name AS city_name, c.slug AS city_slug, c.state AS state, c.timezone AS city_timezone
                          FROM articles a JOIN cities c ON c.id = a.city_id';

    /**
     * Sections that are not a city on the city list: their stories belong on their
     * own page and are kept out of the mixed feeds (home rail, latest, top stories,
     * site-wide search) so the section stays a section. RSS and the sitemap still
     * carry them.
     */
    public const SOLO_SLUGS = ['navajo-nation'];

    /** SQL fragment keeping solo sections out of a mixed feed. */
    private static function notSolo(string $column = 'a.city_id'): string
    {
        // a subquery, not a join: list() counts rows without joining cities
        return $column . ' NOT IN (SELECT id FROM cities WHERE slug IN ('
            . implode(',', array_fill(0, count(self::SOLO_SLUGS), '?')) . '))';
    }

    public static function isSolo(array $row): bool
    {
        return in_array((string) ($row['city_slug'] ?? $row['slug'] ?? ''), self::SOLO_SLUGS, true);
    }

    /** The city row for a solo section, by slug. */
    public static function solo(string $slug): ?array
    {
        $st = Db::pdo()->prepare('SELECT id, slug, name, state FROM cities WHERE slug = ? AND enabled = 1');
        $st->execute([$slug]);
        return $st->fetch() ?: null;
    }

    public static function list(int $page, int $size, ?string $q = null, ?int $cityId = null,
                                string $status = 'published', string $sort = 'latest',
                                bool $hideSolo = false): array
    {
        $page = max(1, min($page, 100000));
        $size = max(1, min($size, 100));
        $status = in_array($status, ['published', 'needs_review', 'failed_check', 'approved'], true) ? $status : 'published';
        $sort = in_array($sort, ['latest', 'views', 'meeting_date'], true) ? $sort : 'latest';

        $where = ['a.status = ?'];
        $params = [$status];
        if ($cityId) {
            $where[] = 'a.city_id = ?';
            $params[] = $cityId;
        } elseif ($hideSolo) {
            $where[] = self::notSolo();
            $params = array_merge($params, self::SOLO_SLUGS);
        }

        $q = $q !== null ? trim($q) : '';
        // Boolean mode first, so every word is required and quoted runs stay exact phrases.
        // Natural language is the recall fallback, then a headline LIKE for queries the
        // fulltext index cannot serve at all (everything under its 3 character minimum).
        $modes = [''];
        if ($q !== '') {
            $modes = self::booleanQuery($q) !== '' ? ['boolean', 'natural', 'like'] : ['like'];
        }

        $total = 0;
        $sql = '';
        $sqlParams = [];
        $order = '';
        $sqlOrderParams = [];
        foreach ($modes as $mode) {
            $w = implode(' AND ', $where);
            $wParams = $params;
            $orderParams = [];
            $order = match ($sort) {
                'views' => 'a.views DESC, a.published_at DESC',
                'meeting_date' => 'a.meeting_date DESC, a.published_at DESC, a.id DESC',
                default => 'a.published_at DESC, a.id DESC',
            };
            if ($mode !== '') {
                [$clause, $clauseParams, $clauseOrder, $clauseOrderParams] = self::searchClause($q, $mode);
                $w .= ' AND ' . $clause;
                $wParams = array_merge($wParams, $clauseParams);
                $order = $clauseOrder !== '' ? $clauseOrder . ', ' . $order : $order;
                $orderParams = $clauseOrderParams;
            }
            $st = Db::pdo()->prepare("SELECT COUNT(*) FROM articles a WHERE $w");
            $st->execute($wParams);
            $total = (int) $st->fetchColumn();
            $sql = self::JOIN . " WHERE $w";
            $sqlParams = $wParams;
            $sqlOrderParams = $orderParams;
            if ($total > 0) {
                break;
            }
        }

        $offset = ($page - 1) * $size;
        $st = Db::pdo()->prepare($sql . " ORDER BY $order LIMIT $size OFFSET $offset");
        $st->execute(array_merge($sqlParams, $sqlOrderParams));
        return ['rows' => $st->fetchAll(), 'total' => $total];
    }

    /**
     * One WHERE clause and its matching ORDER for a search mode, so the modes can be tried
     * in order without rebuilding the query by hand at each call site.
     *
     * @return array{0: string, 1: list<string>, 2: string, 3: list<string>}
     */
    private static function searchClause(string $q, string $mode): array
    {
        if ($mode === 'like') {
            $like = '%' . self::likeEscape($q) . '%';
            return ['(a.headline LIKE ? OR a.summary LIKE ?)', [$like, $like], '', []];
        }
        $expr = $mode === 'boolean'
            ? 'MATCH(a.headline,a.summary,a.body) AGAINST (? IN BOOLEAN MODE)'
            : 'MATCH(a.headline,a.summary,a.body) AGAINST (? IN NATURAL LANGUAGE MODE)';
        $param = $mode === 'boolean' ? self::booleanQuery($q) : $q;
        return [$expr, [$param], $expr . ' DESC', [$param]];
    }

    /**
     * Turn typed text into a BOOLEAN MODE expression: quoted runs become required exact
     * phrases, bare words become required prefixes. Plain natural language ORs the words,
     * so "data center" listed every article holding either one of them.
     *
     * Returns '' when nothing usable survives, which happens when every word is shorter
     * than the index's 3 character minimum.
     */
    private static function booleanQuery(string $q): string
    {
        // smart quotes from phones and desktop autocorrect
        $q = str_replace(["\u{201C}", "\u{201D}", "\u{201E}"], '"', $q);

        $parts = [];
        $phrases = [];
        if (preg_match_all('/"([^"]{1,120})"/', $q, $m)) {
            foreach ($m[1] as $phrase) {
                $clean = self::booleanWords($phrase);
                if ($clean !== '') {
                    $phrases[] = '+"' . $clean . '"';
                }
            }
        }
        if ($phrases) {
            $parts = $phrases;
        }
        $rest = (string) preg_replace('/"[^"]{1,120}"/', ' ', $q);
        foreach (preg_split('/\s+/', $rest) ?: [] as $chunk) {
            // a hyphenated or punctuated chunk can clean up to more than one word
            foreach (explode(' ', self::booleanWords($chunk)) as $word) {
                // the index drops tokens under 3 characters, so requiring them returns nothing
                if ($word !== '' && mb_strlen($word) >= 3) {
                    $parts[] = '+' . $word . '*';
                }
            }
        }
        return implode(' ', $parts);
    }

    /** Strip BOOLEAN MODE operators and punctuation, collapse runs of spaces. */
    private static function booleanWords(string $s): string
    {
        $s = (string) preg_replace('/[^\p{L}\p{N}\s]+/u', ' ', $s);
        return trim((string) preg_replace('/\s+/', ' ', $s));
    }

    /**
     * Neutralise LIKE wildcards so a typed "%" or "_" means the character, not "anything".
     * The driver quotes the value; the backslash escape is MySQL's default for LIKE.
     */
    private static function likeEscape(string $s): string
    {
        return (string) preg_replace('/([%_\\\\])/', '\\\\$1', $s);
    }

    /** Lead story for the front page: newest meeting-dated published piece. */
    public static function lead(): ?array
    {
        $st = Db::pdo()->prepare(self::JOIN . " WHERE a.status='published' AND "
            . self::notSolo() . "
            ORDER BY a.meeting_date DESC, a.published_at DESC, a.id DESC LIMIT 1");
        $st->execute(self::SOLO_SLUGS);
        return $st->fetch() ?: null;
    }

    /** Compact "right now" rail: newest meetings, headline + city + date. */
    public static function rightNow(int $limit = 7, ?int $excludeId = null): array
    {
        $sql = self::JOIN . " WHERE a.status='published' AND " . self::notSolo();
        $params = self::SOLO_SLUGS;
        if ($excludeId) {
            $sql .= ' AND a.id <> ?';
            $params[] = $excludeId;
        }
        // Order by the meeting the story covers, not when it happened to be published.
        $sql .= ' ORDER BY a.meeting_date DESC, a.published_at DESC, a.id DESC LIMIT '
            . max(1, min($limit, 20));
        $st = Db::pdo()->prepare($sql);
        $st->execute($params);
        return $st->fetchAll();
    }

    /** Cities with the most recent published stories, for the section blocks. */
    public static function topCities(int $limit = 3, array $exclude = []): array
    {
        $sql = "SELECT c.id, c.slug, c.name, c.state, COUNT(a.id) AS n, MAX(a.published_at) AS latest
                FROM cities c JOIN articles a ON a.city_id = c.id AND a.status='published'
                WHERE c.enabled = 1 AND " . self::notSolo('c.id');
        $params = self::SOLO_SLUGS;
        if ($exclude) {
            $sql .= ' AND c.id NOT IN (' . implode(',', array_fill(0, count($exclude), '?')) . ')';
            $params = array_merge($params, $exclude);
        }
        $sql .= ' GROUP BY c.id ORDER BY latest DESC LIMIT ' . max(1, min($limit, 8));
        $st = Db::pdo()->prepare($sql);
        $st->execute($params);
        return $st->fetchAll();
    }

    public static function byCity(int $cityId, int $limit = 4): array
    {
        $st = Db::pdo()->prepare(self::JOIN . " WHERE a.city_id = ? AND a.status='published'
            ORDER BY a.published_at DESC, a.id DESC LIMIT " . max(1, min($limit, 12)));
        $st->execute([$cityId]);
        return $st->fetchAll();
    }

    public static function related(array $article, int $limit = 3): array
    {
        $st = Db::pdo()->prepare(self::JOIN . " WHERE a.status='published' AND a.city_id = ? AND a.id <> ?
            ORDER BY a.published_at DESC LIMIT " . max(1, min($limit, 6)));
        $st->execute([(int) $article['city_id'], (int) $article['id']]);
        return $st->fetchAll();
    }

    public static function get(string $slug, ?int $cityId = null): ?array
    {
        if ($cityId) {
            $st = Db::pdo()->prepare(self::JOIN . ' WHERE a.slug = ? AND a.city_id = ?');
            $st->execute([$slug, $cityId]);
        } else {
            $st = Db::pdo()->prepare(self::JOIN . ' WHERE a.slug = ?');
            $st->execute([$slug]);
        }
        $row = $st->fetch() ?: null;
        if ($row) {
            try {
                Db::pdo()->prepare('UPDATE articles SET views = views + 1 WHERE id = ?')->execute([$row['id']]);
            } catch (\Throwable $e) {
                // view counting is best-effort
            }
        }
        return $row;
    }

    public static function urls(int $articleId): array
    {
        $st = Db::pdo()->prepare('SELECT url, kind, label, position FROM source_urls WHERE article_id = ? ORDER BY position DESC');
        $st->execute([$articleId]);
        return $st->fetchAll() ?: [];
    }

    public static function cities(): array
    {
        return Db::pdo()->query('SELECT id,slug,name,state FROM cities WHERE enabled=1 ORDER BY name')->fetchAll();
    }

    public static function states(): array
    {
        $rows = Db::pdo()->query('SELECT DISTINCT state FROM cities WHERE enabled=1 ORDER BY state')->fetchAll();
        return array_column($rows, 'state') ?: [];
    }

    public static function citiesByState(string $state): array
    {
        $st = Db::pdo()->prepare('SELECT id,slug,name FROM cities WHERE enabled=1 AND state=? ORDER BY name');
        $st->execute([strtolower($state)]);
        return $st->fetchAll() ?: [];
    }

    public static function cityByStateSlug(string $state, string $slug): ?array
    {
        $st = Db::pdo()->prepare('SELECT id,slug,name,state FROM cities WHERE state=? AND slug=?');
        $st->execute([strtolower($state), $slug]);
        return $st->fetch() ?: null;
    }

    /** Resolve a typed query like "casa grand" to one city when unambiguous. */
    public static function cityByQuery(string $q): ?array
    {
        $q = strtolower(trim($q));
        if ($q === '') {
            return null;
        }
        $q = preg_replace('/\s+/', '-', $q);
        $q = preg_replace('/-(az|arizona)$/', '', $q);
        $like = self::likeEscape($q) . '%';
        $st = Db::pdo()->prepare('SELECT id,slug,name,state FROM cities WHERE slug LIKE ? OR LOWER(name) LIKE ? LIMIT 2');
        $st->execute([$like, $like]);
        $rows = $st->fetchAll();
        return count($rows) === 1 ? $rows[0] : null;
    }

    public static function articleUrl(array $a): string
    {
        return '/' . strtolower($a['state'] ?? 'az') . '/' . rawurlencode($a['city_slug']) . '/' . rawurlencode($a['slug']);
    }

    /**
     * City page URL for either an article row (which carries city_slug) or a city
     * row (which carries slug).
     */
    public static function cityUrl(array $row): string
    {
        $slug = (string) ($row['city_slug'] ?? $row['slug'] ?? '');
        $state = (string) ($row['state'] ?? 'az');
        return '/' . strtolower($state) . '/' . rawurlencode($slug);
    }

    /** State index page, e.g. "/az". */
    public static function stateUrl(string $state): string
    {
        return '/' . strtolower($state);
    }

    /**
     * "Thatcher, AZ" for any row carrying a city: article rows use city_name,
     * city rows use name. Used everywhere a city is shown to a reader.
     */
    public static function cityLabel(array $row, ?string $state = null): string
    {
        $name = trim((string) ($row['city_name'] ?? $row['name'] ?? ''));
        $code = strtoupper(trim((string) ($state ?? $row['state'] ?? '')));
        if ($name === '') {
            return '';
        }
        // a nation is not a city in a state: "Navajo Nation", never "Navajo Nation, AZ"
        if ($code === '' || self::isSolo($row)) {
            return $name;
        }
        return $name . ', ' . $code;
    }

    /** Full name for a two-letter state code: "az" -> "Arizona". */
    public static function stateName(?string $code): string
    {
        $code = strtolower(trim((string) $code));
        return self::STATE_NAMES[$code] ?? strtoupper($code);
    }

    /** Cities of one state with how many published stories each holds, A-Z. */
    public static function citiesForState(string $state): array
    {
        $st = Db::pdo()->prepare(
            "SELECT c.id, c.slug, c.name, c.state, COUNT(a.id) AS stories
             FROM cities c
             LEFT JOIN articles a ON a.city_id = c.id AND a.status = 'published'
             WHERE c.enabled = 1 AND c.state = ?
             GROUP BY c.id, c.slug, c.name, c.state
             ORDER BY c.name"
        );
        $st->execute([strtolower(trim($state))]);
        return $st->fetchAll() ?: [];
    }

    private const STATE_NAMES = [
        'al' => 'Alabama', 'ak' => 'Alaska', 'az' => 'Arizona', 'ar' => 'Arkansas',
        'ca' => 'California', 'co' => 'Colorado', 'ct' => 'Connecticut', 'de' => 'Delaware',
        'dc' => 'District of Columbia', 'fl' => 'Florida', 'ga' => 'Georgia', 'hi' => 'Hawaii',
        'id' => 'Idaho', 'il' => 'Illinois', 'in' => 'Indiana', 'ia' => 'Iowa',
        'ks' => 'Kansas', 'ky' => 'Kentucky', 'la' => 'Louisiana', 'me' => 'Maine',
        'md' => 'Maryland', 'ma' => 'Massachusetts', 'mi' => 'Michigan', 'mn' => 'Minnesota',
        'ms' => 'Mississippi', 'mo' => 'Missouri', 'mt' => 'Montana', 'ne' => 'Nebraska',
        'nv' => 'Nevada', 'nh' => 'New Hampshire', 'nj' => 'New Jersey', 'nm' => 'New Mexico',
        'ny' => 'New York', 'nc' => 'North Carolina', 'nd' => 'North Dakota', 'oh' => 'Ohio',
        'ok' => 'Oklahoma', 'or' => 'Oregon', 'pa' => 'Pennsylvania', 'ri' => 'Rhode Island',
        'sc' => 'South Carolina', 'sd' => 'South Dakota', 'tn' => 'Tennessee', 'tx' => 'Texas',
        'ut' => 'Utah', 'vt' => 'Vermont', 'va' => 'Virginia', 'wa' => 'Washington',
        'wv' => 'West Virginia', 'wi' => 'Wisconsin', 'wy' => 'Wyoming',
    ];

    /**
     * Document dates are wall-clock in the source city's zone; the published fallback
     * is an instant and follows the reader. See Time.
     */
    /**
     * Absolute URL of a city's social-share card, or '' when that city has none.
     * The 1200x630 JPEG exists because Facebook and Teams do not reliably render WebP.
     */
    public static function shareImage(array $row): string
    {
        $slug = (string) ($row['city_slug'] ?? $row['slug'] ?? '');
        $state = strtolower((string) ($row['state'] ?? 'az'));
        if ($slug === '') {
            return '';
        }
        $rel = '/assets/images/cities/' . $state . '/og/' . $slug . '.jpg';
        return is_file(WEB_ROOT . $rel) ? Config::siteUrl() . $rel : '';
    }

    public static function shareImageAlt(array $row): string
    {
        return self::cityLabel($row);
    }

    /**
     * Display line for a story's date, naming what the date is. A document date is the
     * meeting being reported, so it says so; the fallback is when we published.
     */
    public static function dateLine(?string $meetingDate, ?string $publishedAt = null, ?string $cityZone = null): string
    {
        if ($meetingDate) {
            return 'Meeting date: ' . Time::wallDate($meetingDate, $cityZone);
        }
        return $publishedAt ? 'Published ' . Time::instant($publishedAt, $cityZone) : '';
    }

    public static function dateLabel(?string $meetingDate, ?string $publishedAt = null, ?string $cityZone = null): string
    {
        if ($meetingDate) {
            return Time::wallDate($meetingDate, $cityZone);
        }
        return Time::instant($publishedAt, $cityZone);
    }

    public static function timeLabel(?string $publishedAt): string
    {
        $ts = $publishedAt ? strtotime($publishedAt) : 0;
        if (!$ts) {
            return '';
        }
        $mins = (int) floor((time() - $ts) / 60);
        if ($mins < 60) {
            return max(1, $mins) . 'm ago';
        }
        if ($mins < 1440) {
            return (int) floor($mins / 60) . 'h ago';
        }
        return date('M j', $ts);
    }
}
