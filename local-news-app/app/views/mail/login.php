<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** @var string $link @var string $name */
$name = trim($name ?? '');
$greet = $name !== '' ? 'Hi ' . $name . ',' : 'Hello,';

$button = '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:22px 0"><tr>'
    . '<td style="background:#14213d"><a href="' . e_html($link) . '" '
    . 'style="display:inline-block;padding:13px 24px;font:700 15px Arial,sans-serif;color:#ffffff;text-decoration:none">'
    . 'Sign in</a></td></tr></table>';

return [
    'subject' => 'Your sign-in link for ' . Config::siteName(),
    'heading' => 'Tap to sign in',
    'html' => '<p style="margin:0 0 14px">' . e_html($greet) . '</p>'
        . '<p style="margin:0 0 6px">Here is your one-time link to ' . e_html(Config::siteName()) . '. It signs you in and is good once.</p>'
        . $button
        . '<p style="margin:0 0 14px;font:400 13px/1.6 Arial,sans-serif;color:#6b6b6b">The link expires shortly. '
        . 'If it has gone stale, request a fresh one on the sign-in page.</p>'
        . '<p style="margin:0 0 14px;font:400 13px/1.6 Arial,sans-serif;color:#6b6b6b">If this was not you, ignore this email. Nothing changed.</p>'
        . '<p style="margin:22px 0 0;font:400 12px/1.6 Arial,sans-serif;color:#6b6b6b;word-break:break-all">'
        . 'Button not working? Paste this into your browser:<br>' . e_html($link) . '</p>',
    'text' => $greet . "\n\nYour one-time sign-in link for " . Config::siteName() . ":\n" . $link
        . "\n\nThe link expires shortly. If it has gone stale, request a fresh one on the sign-in page."
        . "\n\nIf this was not you, ignore this email.",
];
