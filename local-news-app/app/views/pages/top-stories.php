<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $rows @var int $page @var int $pages @var int $total @var array|null $cityRow */
?>
<header class="page-head">
  <h1><?= View::e($cityRow ? 'Top stories in ' . Articles::cityLabel($cityRow) : 'Top stories') ?></h1>
  <p class="page-blurb">What neighbors are reading right now.</p>
  <?php View::partial('search-pill', ['stateSel' => (string) ($cityRow['state'] ?? ''), 'citySel' => (string) ($cityRow['slug'] ?? ''), 'q' => '']); ?>
</header>

<?php if (!$rows): ?>
  <p class="empty">Nothing ranked yet.</p>
<?php else: ?>
  <ol class="ranked">
    <?php foreach ($rows as $i => $r): ?>
      <li>
        <span class="rank-num" aria-hidden="true"><?= $i + 1 + ($page - 1) * 10 ?></span>
        <div>
          <a class="kicker" href="<?= View::e(Articles::cityUrl($r)) ?>"><?= View::e(Articles::cityLabel($r)) ?></a>
          <h3><a href="<?= View::e(Articles::articleUrl($r)) ?>"><?= View::e($r['headline']) ?></a></h3>
          <p class="rank-meta"><?= View::e(Articles::dateLine($r['meeting_date'] ?? null, $r['published_at'] ?? null, $r['city_timezone'] ?? null)) ?>
            &middot; <?= (int) $r['views'] ?> views</p>
        </div>
      </li>
    <?php endforeach; ?>
  </ol>
<?php endif; ?>

<?php View::partial('pager', ['page' => $page, 'pages' => $pages, 'base' => '/top-stories', 'params' => []]); ?>
