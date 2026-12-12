<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $rows */
?>
<header class="page-head">
  <p class="kicker kicker-lg">Video</p>
  <h1>On the ground</h1>
  <p class="page-blurb">Council recaps and community scenes from the newsroom.</p>
</header>

<?php if (!$rows): ?>
  <p class="empty">No video yet.</p>
<?php else: ?>
  <div class="grid grid-3">
    <?php foreach ($rows as $i => $r): ?>
      <article class="card card-video">
        <a class="card-media" href="<?= View::e(Articles::articleUrl($r)) ?>" tabindex="-1" aria-hidden="true">
          <?= View::cover((string) $r['slug'], '', 'card-img', (string) $r['city_name'], (string) ($r['city_slug'] ?? '')) ?>
          <span class="play" aria-hidden="true">&#9654;</span>
        </a>
        <div class="card-body">
          <a class="kicker" href="<?= View::e(Articles::cityUrl($r)) ?>"><?= View::e(Articles::cityLabel($r)) ?></a>
          <h3 class="card-title"><a href="<?= View::e(Articles::articleUrl($r)) ?>"><?= View::e($r['headline']) ?></a></h3>
        </div>
      </article>
    <?php endforeach; ?>
  </div>
<?php endif; ?>
