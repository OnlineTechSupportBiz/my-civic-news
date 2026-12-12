<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/**
 * Mail templates. Each template file returns
 *   ['subject' => string, 'heading' => string, 'html' => string, 'text' => string]
 * and gets wrapped in one table layout so every mail looks the same and works
 * in Gmail/Outlook (tables, inline styles, 600px, no external CSS).
 */
/** Template-scope escaping helper. */
function e_html(?string $s): string
{
    return htmlspecialchars((string) $s, ENT_QUOTES, 'UTF-8');
}

final class Template
{
    /** @return array{subject:string,text:string,html:string} */
    public static function mail(string $name, array $vars = []): array
    {
        $file = BASE_PATH . '/app/views/mail/' . $name . '.php';
        if (!is_file($file)) {
            throw new \RuntimeException('Missing mail template: ' . $name);
        }
        $tpl = (static function (string $__file, array $__vars): array {
            extract($__vars, EXTR_SKIP);
            return require $__file;
        })($file, $vars);

        $unsub = $vars['unsubscribe'] ?? null;
        $text = rtrim((string) ($tpl['text'] ?? ''));
        if ($unsub !== null) {
            $text .= "\n\n--\nYou are getting this because you subscribed to " . Config::siteName()
                . ".\nUnsubscribe: " . $unsub . "\n";
        }

        return [
            'subject' => (string) ($tpl['subject'] ?? Config::siteName()),
            'text' => $text,
            'html' => self::layout((string) ($tpl['heading'] ?? ''), (string) ($tpl['html'] ?? ''), $unsub),
        ];
    }

    /** Branded wrapper: dark masthead, white card, unsubscribe strip. */
    private static function layout(string $heading, string $body, ?string $unsubscribe): string
    {
        $site = self::e(Config::siteName());
        $badge = self::e(Config::siteUrl() . '/assets/images/logo-180.png');
        $home = self::e(Config::siteUrl() . '/');

        $head = $heading !== ''
            ? '<h1 style="margin:0 0 16px;font:800 25px/1.25 Georgia,serif;color:#101418">' . self::e($heading) . '</h1>'
            : '';

        $unsub = $unsubscribe !== null
            ? '<tr><td style="padding:16px 26px;border-top:1px solid #e3e0d8;font:400 12px/1.6 Arial,sans-serif;color:#6b6b6b">'
                . 'You are getting this because you subscribed to ' . $site . '. '
                . '<a href="' . self::e($unsubscribe) . '" style="color:#6f5320">Unsubscribe</a> in one click.</td></tr>'
            : '';

        return '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
            . '<meta name="viewport" content="width=device-width,initial-scale=1">'
            . '<meta name="color-scheme" content="light"><title>' . $site . '</title></head>'
            . '<body style="margin:0;padding:0;background:#f5f4f0">'
            . '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f5f4f0">'
            . '<tr><td align="center" style="padding:24px 12px">'
            . '<table role="presentation" width="600" cellpadding="0" cellspacing="0" '
            . 'style="width:600px;max-width:100%;background:#ffffff;border:1px solid #e3e0d8">'
            . '<tr><td style="background:#101418;padding:14px 26px">'
            . '<a href="' . $home . '" style="text-decoration:none;color:#ffffff;font:700 15px Arial,sans-serif;letter-spacing:.06em">'
            . '<img src="' . $badge . '" width="26" height="26" alt="" '
            . 'style="vertical-align:middle;border-radius:50%;margin-right:8px;border:0">' . strtoupper($site) . '</a></td></tr>'
            . '<tr><td style="padding:26px 26px 8px;font:400 16px/1.65 Arial,sans-serif;color:#22262b">'
            . $head . $body . '</td></tr>'
            . '<tr><td style="padding:4px 26px 24px;font:700 12px Arial,sans-serif">'
            . '<a href="' . $home . '" style="color:#14213d">Read the site &rarr;</a></td></tr>'
            . $unsub
            . '</table></td></tr></table></body></html>';
    }

    private static function e(string $s): string
    {
        return htmlspecialchars($s, ENT_QUOTES, 'UTF-8');
    }
}
