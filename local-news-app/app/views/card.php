<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/**
 * Story card.
 * @var array $a      article row (city_name, city_slug, state, slug, headline, summary, meeting_date, published_at)
 * @var string $kind  list | grid | wide
 */
$kind = $kind ?? 'grid';
$url = Articles::articleUrl($a);
$date = Articles::dateLine($a['meeting_date'] ?? null, $a['published_at'] ?? null, $a['city_timezone'] ?? null);
?>
<article class="card card-<?= View::e($kind) ?>">
  <?php if ($kind !== 'list'): ?>
    <a class="card-media" href="<?= View::e($url) ?>" tabindex="-1" aria-hidden="true">
      <?= View::cover((string) $a['slug'], '', 'card-img', (string) $a['city_name'], (string) ($a['city_slug'] ?? '')) ?>
    </a>
  <?php endif; ?>
  <div class="card-body">
    <a class="kicker" href="<?= View::e(Articles::cityUrl($a)) ?>"><?= View::e(Articles::cityLabel($a)) ?></a>
    <h3 class="card-title"><a href="<?= View::e($url) ?>"><?= View::e($a['headline']) ?></a></h3>
    <?php if ($kind !== 'list' && !empty($a['summary'])): ?>
      <p class="card-excerpt"><?= View::e(mb_substr((string) $a['summary'], 0, 130)) ?></p>
    <?php endif; ?>
    <?php if ($date !== ''): ?>
      <p class="card-date"><?= View::e($date) ?></p>
    <?php endif; ?>
  </div>
</article>
