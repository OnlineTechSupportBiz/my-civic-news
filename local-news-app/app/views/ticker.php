<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
$tick = [];
try {
    $tick = Articles::rightNow(8);
} catch (\Throwable $e) {
    $tick = [];
}
if (!$tick) {
    return;
}
?>
<div class="ticker">
  <div class="ticker-in">
    <a class="ticker-label" href="/latest" title="Every story, newest first">Latest</a>
    <div class="ticker-viewport">
      <div class="ticker-track">
        <?php for ($pass = 0; $pass < 2; $pass++): ?>
          <?php foreach ($tick as $t): ?>
            <a class="ticker-item" href="<?= View::e(Articles::articleUrl($t)) ?>"<?= $pass ? ' aria-hidden="true" tabindex="-1"' : '' ?>><?= View::e($t['headline']) ?></a>
            <span class="ticker-sep" aria-hidden="true">/</span>
          <?php endforeach; ?>
        <?php endfor; ?>
      </div>
    </div>
  </div>
</div>
