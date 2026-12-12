<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $rows */
?>
<header class="page-head">
  <p class="kicker kicker-lg">Features</p>
  <h1>Stories behind the headlines</h1>
  <p class="page-blurb">The reporting the daily agenda items leave out.</p>
</header>

<?php if (!$rows): ?>
  <p class="empty">Features land here soon.</p>
<?php else: ?>
  <div class="grid grid-3">
    <?php foreach ($rows as $r): ?>
      <?php View::partial('card', ['a' => $r, 'kind' => 'grid']); ?>
    <?php endforeach; ?>
  </div>
<?php endif; ?>
