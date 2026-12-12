<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** FeedController: route rss. */
final class FeedController extends Controller
{
    public function index(): void
    {
        // RSS 2.0 of the newest published meetings. No page shell. Ordered by meeting date:
        // the site is about what councils are about to take up, so an upcoming 19 November
        // meeting outranks a recap of a 3 November one.
        header('Content-Type: application/rss+xml; charset=utf-8');

        $rows = Articles::list(1, 30, null, null, 'published', 'meeting_date')['rows'];
        $xml = new \XMLWriter();
        $xml->openMemory();
        $xml->startDocument('1.0', 'UTF-8');
        $xml->startElement('rss');
        $xml->writeAttribute('version', '2.0');
        $xml->writeAttribute('xmlns:atom', 'http://www.w3.org/2005/Atom');
        $xml->startElement('channel');
        $xml->writeElement('title', Config::siteName());
        $xml->writeElement('link', Config::siteUrl() . '/');
        $xml->writeElement('description', Config::siteTagline());
        $xml->writeElement('language', 'en-us');
        $xml->startElement('atom:link');
        $xml->writeAttribute('href', Config::siteUrl() . '/rss.xml');
        $xml->writeAttribute('rel', 'self');
        $xml->writeAttribute('type', 'application/rss+xml');
        $xml->endElement();

        foreach ($rows as $row) {
            $url = Config::siteUrl() . Articles::articleUrl($row);
            $xml->startElement('item');
            $xml->writeElement('title', (string) $row['headline']);
            $xml->writeElement('link', $url);
            $xml->startElement('guid');
            $xml->writeAttribute('isPermaLink', 'true');
            $xml->text($url);
            $xml->endElement();
            $xml->writeElement('pubDate', date(DATE_RSS, strtotime((string) ($row['meeting_date'] ?? $row['published_at']))));
            $xml->writeElement('category', (string) $row['city_name']);
            $xml->writeElement('description', (string) $row['summary']);
            $xml->endElement();
        }

        $xml->endElement();
        $xml->endElement();
        $xml->endDocument();
        echo $xml->outputMemory();
    }
}
