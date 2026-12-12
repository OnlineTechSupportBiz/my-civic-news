<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

use League\CommonMark\Extension\CommonMark\Node\Block\HtmlBlock;
use League\CommonMark\GithubFlavoredMarkdownConverter;
use League\CommonMark\Environment\Environment;

final class Markdown
{
    private static ?GithubFlavoredMarkdownConverter $converter = null;

    /** Turn ISO dates (2026-11-04) into human dates (November 4, 2026). */
    public static function dateConvert(string $text): string
    {
        // skip dates glued into slugs (…/tucson-2026-11-17-meeting)
        return preg_replace_callback('/(?<![\w-])(\d{4})-(\d{2})-(\d{2})(?![\w-])/', static function (array $m): string {
            $ts = strtotime($m[1] . '-' . $m[2] . '-' . $m[3]);
            return $ts ? date('F j, Y', $ts) : $m[0];
        }, $text);
    }

    public static function render(string $md): string
    {
        self::$converter ??= new GithubFlavoredMarkdownConverter([
            'html_input' => 'strip',
            'allow_unsafe_links' => false,
        ]);
        return self::$converter->convert(self::dateConvert($md))->getContent();
    }
}
