<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/**
 * Share row for a story.
 *
 * Facebook reads the page's Open Graph tags, which carry the city card as the image, so the
 * sharer only needs the URL. Instagram has no web share endpoint, so the button copies a
 * ready caption (city, state, description, link) and opens Instagram for pasting.
 *
 * @var array $article
 */
$shareUrl = Config::siteUrl() . Articles::articleUrl($article);
$shareCity = Articles::cityLabel($article);
$shareDesc = trim(preg_replace('/\s+/', ' ', (string) ($article['summary'] ?? '')) ?? '');
$shareDesc = rtrim(mb_substr($shareDesc, 0, 240), " .,;:");
$shareCaption = $shareCity . ': ' . $shareDesc . '. ' . $shareUrl;
?>
<div class="share" data-share-caption="<?= View::e($shareCaption) ?>" data-share-url="<?= View::e($shareUrl) ?>">
  <span class="share-label">Share this story</span>
  <a class="share-btn" href="https://www.facebook.com/sharer/sharer.php?u=<?= View::e(rawurlencode($shareUrl)) ?>"
     target="_blank" rel="noopener"
     data-popup="share">Facebook</a>
  <button class="share-btn" type="button" data-share="instagram">Instagram</button>
  <button class="share-btn" type="button" data-share="copy">Copy caption</button>
  <span class="share-note" role="status" aria-live="polite"></span>
</div>
