<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** @var string $link */
return [
    'subject' => 'Confirm your ' . Config::siteName() . ' newsletter',
    'heading' => 'One tap to subscribe',
    'html' => '<p style="margin:0 0 14px">Thanks for signing up for the ' . e_html(Config::siteName())
        . ' newsletter: the week in local government, sourced and short.</p>'
        . '<p style="margin:0 0 6px">Confirm your address and it starts with the next issue.</p>'
        . '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:22px 0"><tr>'
        . '<td style="background:#14213d"><a href="' . e_html($link) . '" '
        . 'style="display:inline-block;padding:13px 24px;font:700 15px Arial,sans-serif;color:#ffffff;text-decoration:none">'
        . 'Confirm subscription</a></td></tr></table>'
        . '<p style="margin:0 0 14px;font:400 13px/1.6 Arial,sans-serif;color:#6b6b6b">You will get one email per issue, '
        . 'each with a one-click unsubscribe. We never pass your address to anyone else.</p>'
        . '<p style="margin:0 0 14px;font:400 13px/1.6 Arial,sans-serif;color:#6b6b6b">Signed up by mistake? Ignore this '
        . 'email and nothing is sent.</p>'
        . '<p style="margin:22px 0 0;font:400 12px/1.6 Arial,sans-serif;color:#6b6b6b;word-break:break-all">'
        . 'Button not working? Paste this into your browser:<br>' . e_html($link) . '</p>',
    'text' => "Thanks for signing up for the " . Config::siteName() . " newsletter.\n\n"
        . "Confirm your address:\n" . $link . "\n\n"
        . "You will get one email per issue, each with a one-click unsubscribe.\n\n"
        . "Signed up by mistake? Ignore this email.",
];
