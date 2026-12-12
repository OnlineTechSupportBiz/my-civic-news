<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** @var string $bodyMd @var string $preheader @var string $unsubscribe @var string $name */
$name = trim($name ?? '');
$greet = $name !== '' ? 'Hi ' . $name . ',' : 'Hello,';

// a bare URL on its own line becomes a labelled link, so a hand-written or
// model-written draft never ships a naked url
$md = preg_replace('/^[ \t]*(https?:\/\/\S+)[ \t]*$/m', "\n\n[Read the story](`$1`)\n\n", (string) ($bodyMd ?? '')) ?? '';
$md = preg_replace("/\n{3,}/", "\n\n", $md) ?? $md;
$md = preg_replace('/`(https?:\/\/\S+)`/', '$1', $md) ?? $md;
// inline bare urls outside markdown links
$md = preg_replace('/(?<!\()(https?:\/\/[^\s\)\]]+)/', '<$1>', $md) ?? $md;
$body = Markdown::render($md);
// email clients ignore most CSS: give the rendered markdown inline sizing
$body = str_replace(
    ['<h2>', '<h3>', '<p>', '<ul>', '<ol>', '<li>', '<blockquote>', '<a '],
    ['<h2 style="margin:24px 0 10px;font:800 20px/1.3 Georgia,serif;color:#101418">',
     '<h3 style="margin:20px 0 8px;font:700 17px/1.3 Arial,sans-serif;color:#101418">',
     '<p style="margin:0 0 15px">',
     '<ul style="margin:0 0 16px;padding-left:22px">',
     '<ol style="margin:0 0 16px;padding-left:22px">',
     '<li style="margin:0 0 10px">',
     '<blockquote style="margin:0 0 16px;padding:10px 16px;border-left:3px solid #b08a3e;color:#4a4a4a">',
     '<a style="color:#14213d" '],
    $body
);

return [
    'subject' => (string) ($subject ?? ''),
    'heading' => '',
    'html' => ($preheader !== '' ? '<p style="margin:0 0 18px;font:400 14px/1.6 Arial,sans-serif;color:#6b6b6b">'
            . e_html($preheader) . '</p>' : '')
        . '<p style="margin:0 0 15px">' . e_html($greet) . '</p>'
        . $body,
    'text' => $greet . "\n\n" . Markdown::dateConvert(preg_replace('/[#*_>`]/', '', (string) ($bodyMd ?? '')) ?? ''),
];
