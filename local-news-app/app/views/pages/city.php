<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $cityRow @var array|null $lead @var array $rows @var int $page @var int $pages @var string $stateName */
?>
<header class="page-head">
  <a class="kicker kicker-lg" href="<?= View::e(Articles::stateUrl((string) $cityRow['state'])) ?>"><?= View::e($stateName) ?></a>
  <h1><?= View::e(Articles::cityLabel($cityRow)) ?></h1>
  <p class="page-blurb">Council decisions and community stories, newest meeting first.</p>
  <p><a href="<?= View::e(Articles::stateUrl((string) $cityRow['state'])) ?>">All cities in <?= View::e($stateName) ?> &rarr;</a></p>
</header>

<?php if ($lead): ?>
<article class="lead lead-flat">
  <h2 class="lead-title"><a href="<?= View::e(Articles::articleUrl($lead)) ?>"><?= View::e($lead['headline']) ?></a></h2>
  <p class="lead-meta"><?= View::e(Articles::dateLine($lead['meeting_date'] ?? null, $lead['published_at'] ?? null, $lead['city_timezone'] ?? null)) ?></p>
  <p class="lead-excerpt"><?= View::e($lead['summary']) ?></p>
</article>
<?php endif; ?>

<?php if ($rows): ?>
<section class="sec">
  <?php View::partial('section-head', ['label' => 'More from ' . Articles::cityLabel($cityRow), 'more' => null]); ?>
  <div class="grid grid-3">
    <?php foreach ($rows as $r): ?>
      <?php View::partial('card', ['a' => $r, 'kind' => 'grid']); ?>
    <?php endforeach; ?>
  </div>
</section>
<?php endif; ?>

<?php if (!$lead): ?>
  <p class="empty">No stories from <?= View::e(Articles::cityLabel($cityRow)) ?> yet.</p>
<?php endif; ?>

<?php View::partial('pager', ['page' => $page, 'pages' => $pages, 'base' => Articles::cityUrl($cityRow), 'params' => []]); ?>
