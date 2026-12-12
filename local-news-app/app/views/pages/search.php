<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var string $q @var array $rows @var int $total @var int $page @var int $pages @var string $stateSel @var string $citySel @var array|null $cityRow */
?>
<header class="page-head">
  <h1>Search</h1>
  <p class="page-blurb">
    <?php if ($q !== ''): ?>Results for &ldquo;<?= View::e($q) ?>&rdquo;<?php if ($cityRow): ?> in <?= View::e(Articles::cityLabel($cityRow)) ?><?php endif; ?>, <?= (int) $total ?> found.<?php else: ?>Pick a city or type a word.<?php endif; ?>
  </p>
  <?php View::partial('search-pill', ['stateSel' => $stateSel, 'citySel' => $citySel, 'q' => $q]); ?>
</header>

<?php if (!$rows): ?>
  <p class="empty">No stories match. Try a different word.</p>
<?php else: ?>
  <div class="grid grid-3">
    <?php foreach ($rows as $r): ?>
      <?php View::partial('card', ['a' => $r, 'kind' => 'grid']); ?>
    <?php endforeach; ?>
  </div>
<?php endif; ?>

<?php View::partial('pager', [
    'page' => $page,
    'pages' => $pages,
    'base' => '/search',
    'params' => array_filter(['q' => $q, 'state' => $stateSel, 'city' => $citySel]),
]); ?>
