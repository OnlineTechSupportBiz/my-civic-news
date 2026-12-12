<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** @var string $link @var string $name */
$name = trim($name ?? '');
$greet = $name !== '' ? 'Hi ' . $name . ',' : 'Hello,';

return [
    'subject' => 'Confirm your account for ' . Config::siteName(),
    'heading' => 'One tap to join',
    'html' => '<p style="margin:0 0 14px">' . e_html($greet) . '</p>'
        . '<p style="margin:0 0 14px">Thanks for registering with ' . e_html(Config::siteName())
        . '. Confirm your address and the account is yours: bookmarks, comments and a vote in what we cover next.</p>'
        . '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:22px 0"><tr>'
        . '<td style="background:#14213d"><a href="' . e_html($link) . '" '
        . 'style="display:inline-block;padding:13px 24px;font:700 15px Arial,sans-serif;color:#ffffff;text-decoration:none">'
        . 'Confirm my account</a></td></tr></table>'
        . '<p style="margin:0 0 14px;font:400 13px/1.6 Arial,sans-serif;color:#6b6b6b">You can sign in any time after this '
        . 'by asking the sign-in page for a fresh link. No password to remember or lose.</p>'
        . '<p style="margin:0 0 14px;font:400 13px/1.6 Arial,sans-serif;color:#6b6b6b">Registered by mistake? Ignore this '
        . 'email and the account stays dormant.</p>'
        . '<p style="margin:22px 0 0;font:400 12px/1.6 Arial,sans-serif;color:#6b6b6b;word-break:break-all">'
        . 'Button not working? Paste this into your browser:<br>' . e_html($link) . '</p>',
    'text' => $greet . "\n\nConfirm your " . Config::siteName() . " account (bookmarks and comments) with this link:\n"
        . $link . "\n\nAfter this you can sign in any time by requesting a fresh link. There is no password."
        . "\n\nRegistered by mistake? Ignore this email.",
];
