<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $rows @var int $total @var int $page @var int $pages */
?>
<header class="page-head">
  <h1>Latest</h1>
  <p class="page-blurb">
    <?= number_format((int) $total) ?> stories from council meetings across the state, most recent meeting first.
    <?php if ($pages > 1): ?>Page <?= (int) $page ?> of <?= (int) $pages ?>.<?php endif; ?>
  </p>
</header>

<?php if (!$rows): ?>
  <p class="empty">No published stories yet.</p>
<?php else: ?>
  <div class="grid grid-3">
    <?php foreach ($rows as $r): ?>
      <?php View::partial('card', ['a' => $r, 'kind' => 'grid']); ?>
    <?php endforeach; ?>
  </div>
<?php endif; ?>

<?php View::partial('pager', ['page' => $page, 'pages' => $pages, 'base' => '/latest', 'params' => []]); ?>
