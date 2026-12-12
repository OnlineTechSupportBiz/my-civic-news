<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $user @var array $rows @var array $cities @var string $city @var int $total @var int $page @var int $pages */
$base = '/profile/comments' . ($city !== '' ? '?city=' . urlencode($city) . '&' : '?');
?>
<section class="activity">
  <div class="activity-main">
    <h1>Stories you commented on</h1>

    <?php if ($rows === []): ?>
      <p class="profile-empty">Nothing here yet. Comment on a story and it shows up on this page.</p>
    <?php else: ?>
      <ol class="activity-list">
        <?php foreach ($rows as $r): ?>
          <li>
            <a class="activity-title" href="/<?= View::e($r['state']) ?>/<?= View::e($r['city_slug']) ?>/<?= View::e($r['slug']) ?>"><?= View::e($r['headline']) ?></a>
            <p class="activity-meta">
              <?= View::e(Articles::cityLabel($r)) ?> &middot;
              <?= (int) $r['comment_count'] ?> comment<?= (int) $r['comment_count'] === 1 ? '' : 's' ?> &middot;
              last <time datetime="<?= View::e(Comments::when((string) $r['last_at'])[0]) ?>"><?= View::e(Comments::when((string) $r['last_at'])[1]) ?></time>
            </p>
          </li>
        <?php endforeach; ?>
      </ol>

      <?php if ($pages > 1): ?>
        <nav class="pager" aria-label="More pages">
          <?php if ($page > 1): ?><a class="pager-step" href="<?= View::e($base) ?>page=<?= $page - 1 ?>">&larr; Newer</a><?php endif; ?>
          <span class="pager-count">Page <?= $page ?> of <?= $pages ?> &middot; <?= $total ?> stories</span>
          <?php if ($page < $pages): ?><a class="pager-step" href="<?= View::e($base) ?>page=<?= $page + 1 ?>">Older &rarr;</a><?php endif; ?>
        </nav>
      <?php endif; ?>
    <?php endif; ?>
  </div>

  <aside class="activity-rail">
    <p class="rail-head">Your activity</p>
    <ul class="activity-cities">
      <li><a class="<?= $city === '' ? 'is-on' : '' ?>" href="/profile/comments">All cities <span><?= $total ?></span></a></li>
      <?php foreach ($cities as $c): ?>
        <li>
          <a class="<?= $c['slug'] === $city ? 'is-on' : '' ?>" href="/profile/comments?city=<?= View::e($c['slug']) ?>"><?= View::e($c['name']) ?>, <?= View::e(strtoupper($c['state'])) ?> <span><?= (int) $c['stories'] ?></span></a>
        </li>
      <?php endforeach; ?>
    </ul>
    <p class="activity-rail-foot"><a href="/profile">&larr; Your profile</a></p>
  </aside>
</section>
