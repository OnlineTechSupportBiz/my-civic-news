<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var string $stateName @var string $stateCode @var array $cities @var int $total */
?>
<header class="page-head">
  <p class="kicker kicker-lg">Cities</p>
  <h1><?= View::e($stateName) ?></h1>
  <p class="page-blurb">Every city we cover in <?= View::e($stateName) ?>. Pick one to read its council stories.</p>
</header>

<?php if (!$cities): ?>
  <p class="empty">No cities in <?= View::e($stateName) ?> yet.</p>
<?php else: ?>
  <ul class="city-list">
    <?php foreach ($cities as $c): ?>
      <li>
        <a href="<?= View::e(Articles::cityUrl($c)) ?>"><?= View::e(Articles::cityLabel($c)) ?></a>
        <span class="city-count"><?= (int) $c['stories'] ?> <?= (int) $c['stories'] === 1 ? 'story' : 'stories' ?></span>
      </li>
    <?php endforeach; ?>
  </ul>
  <p class="fine"><?= count($cities) ?> cities, <?= (int) $total ?> published <?= (int) $total === 1 ? 'story' : 'stories' ?>.</p>
<?php endif; ?>
