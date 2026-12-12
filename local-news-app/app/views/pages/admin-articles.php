<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
use MyCivicNews\View;
View::partial('admin-nav', ['user' => $user]);

$pillClass = static fn (string $s): string => match ($s) {
    'published' => 'pill-ok',
    'needs_review' => 'pill-warn',
    'failed_check' => 'pill-bad',
    'rejected' => 'pill-mute',
    default => '',
};
$back = array_filter([
    'status' => $status,
    'city' => $city,
    'q' => $q,
    'page' => $page > 1 ? (string) $page : '',
]);
$doneMap = [
    'status' => 'Status updated.',
    'date' => 'Meeting date corrected.',
    'deleted' => 'Article deleted. Its document is unlocked, so a later run can draft it again.',
];
$legend = [
    'needs_review' => 'Freshly drafted and waiting on you. Not public, and it never expires.',
    'approved' => 'You have read it and it is right, but it is still not public until you publish it.',
    'published' => 'Live on the city page, in the sitemap and in RSS feeds.',
    'rejected' => 'Read and thrown away. Pruned after 30 days, and the document stays deduped.',
    'failed_check' => 'The automated check failed. Pruned after 30 days.',
];
?>
<h1 class="page-h1">Articles</h1>
<p class="fine"><?= (int) $total ?> article<?= $total === 1 ? '' : 's' ?> matching. Every status is listed here,
  including ones the public site hides. Open the source document before you approve a story:
  a wrong meeting date or a wrong packet is corrected below the headline.</p>

<?php foreach (array_filter(explode(',', $done)) as $key): ?>
  <?php if (isset($doneMap[$key])): ?><div class="notice ok"><?= View::e($doneMap[$key]) ?></div><?php endif; ?>
<?php endforeach; ?>

<div class="stat-row">
  <?php foreach (AdminArticles::STATUSES as $s): ?>
    <div class="stat"><b><?= (int) ($counts[$s] ?? 0) ?></b><span><?= View::e(str_replace('_', ' ', $s)) ?></span></div>
  <?php endforeach; ?>
</div>

<form method="get" action="/admin/articles" class="admin-filter">
  <label>Status
    <select name="status">
      <option value="">Any</option>
      <?php foreach (AdminArticles::STATUSES as $s): ?>
        <option value="<?= View::e($s) ?>"<?= $status === $s ? ' selected' : '' ?>><?= View::e(str_replace('_', ' ', $s)) ?></option>
      <?php endforeach; ?>
    </select>
  </label>
  <label>City
    <select name="city">
      <option value="">Any</option>
      <?php foreach ($cities as $c): ?>
        <option value="<?= View::e($c['slug']) ?>"<?= $city === $c['slug'] ? ' selected' : '' ?>><?= View::e($c['name'] . ', ' . strtoupper($c['state'])) ?></option>
      <?php endforeach; ?>
    </select>
  </label>
  <label>Headline
    <input name="q" value="<?= View::e($q) ?>" placeholder="part of a headline">
  </label>
  <button class="btn btn-ghost" type="submit">Filter</button>
  <?php if ($status !== '' || $city !== '' || $q !== ''): ?>
    <a class="btn btn-ghost" href="/admin/articles">Clear</a>
  <?php endif; ?>
</form>

<dl class="status-legend">
  <?php foreach ($legend as $s => $meaning): ?>
    <dt><span class="pill <?= $pillClass($s) ?>"><?= View::e(str_replace('_', ' ', $s)) ?></span></dt>
    <dd><?= View::e($meaning) ?></dd>
  <?php endforeach; ?>
</dl>

<?php if (!$rows): ?>
  <p class="fine">Nothing matches. Widen the filters.</p>
<?php else: ?>
<div class="queue-list">
  <?php foreach ($rows as $r): $id = (int) $r['id']; ?>
    <article class="queue-card">
      <div class="queue-head">
        <h2 class="queue-headline">
          <a href="/<?= View::e($r['state']) ?>/<?= View::e($r['city_slug']) ?>/<?= View::e($r['slug']) ?>"><?= View::e($r['headline']) ?></a>
        </h2>
        <span class="pill <?= $pillClass((string) $r['status']) ?>"><?= View::e(str_replace('_', ' ', (string) $r['status'])) ?></span>
      </div>

      <p class="queue-meta">
        <?= View::e($r['city_name'] . ', ' . strtoupper((string) $r['state'])) ?>
        &middot; <?= View::e($r['article_type']) ?>
        &middot; added <?= View::e(Time::instant($r['created_at'], null, 'M j, Y g:i a')) ?>
        <?php if ($r['published_at']): ?> &middot; published <?= View::e(Time::instant($r['published_at'], null, 'M j, Y g:i a')) ?><?php endif; ?>
        &middot; <?= (int) $r['views'] ?> views
      </p>

      <?php if (trim((string) $r['check_notes']) !== ''): ?>
        <p class="queue-note"><?= View::e(mb_substr(trim((string) $r['check_notes']), 0, 400)) ?></p>
      <?php endif; ?>

      <div class="queue-sources">
        <span class="queue-label">Source documents</span>
        <?php $urls = $sources[$id] ?? []; ?>
        <?php if (!$urls): ?>
          <span class="fine">none recorded</span>
        <?php else: ?>
          <?php foreach ($urls as $u): ?>
            <?php
              $host = (string) parse_url((string) $u['url'], PHP_URL_HOST);
              $label = trim((string) ($u['label'] ?? ''));
              $text = $label !== ''
                  ? $label
                  : ($u['kind'] === 'document' ? 'Document' : 'Reference') . ($host !== '' ? ' on ' . $host : '');
            ?>
            <a href="<?= View::e($u['url']) ?>" target="_blank" rel="noopener"><?= View::e($text) ?></a>
          <?php endforeach; ?>
        <?php endif; ?>
      </div>

      <form method="post" action="/admin/articles/<?= $id ?>" class="queue-form">
        <?= Csrf::field() ?>
        <?php foreach ($back as $k => $v): ?><input type="hidden" name="back_<?= View::e($k) ?>" value="<?= View::e((string) $v) ?>"><?php endforeach; ?>
        <div class="queue-fields">
          <label>Meeting date
            <input type="date" name="meeting_date" value="<?= View::e((string) $r['meeting_date']) ?>">
          </label>
          <label>Status
            <select name="status">
              <?php foreach (AdminArticles::STATUSES as $s): ?>
                <option value="<?= View::e($s) ?>"<?= $r['status'] === $s ? ' selected' : '' ?>><?= View::e(str_replace('_', ' ', $s)) ?></option>
              <?php endforeach; ?>
            </select>
          </label>
        </div>

        <div class="queue-actions">
          <button class="btn btn-primary btn-sm" type="submit">Save</button>
          <a class="btn btn-ghost btn-sm" href="/<?= View::e($r['state']) ?>/<?= View::e($r['city_slug']) ?>/<?= View::e($r['slug']) ?>" target="_blank" rel="noopener">View story</a>
          <button class="btn btn-ghost btn-sm danger" type="submit"
                  formaction="/admin/articles/<?= $id ?>/delete"
                  data-confirm="Delete this article? It leaves the public site, and a later run can draft the document again.">Delete</button>
        </div>
      </form>
    </article>
  <?php endforeach; ?>
</div>
<?php View::partial('pager', ['page' => $page, 'pages' => $pages, 'base' => '/admin/articles', 'params' => array_filter(['status' => $status, 'city' => $city, 'q' => $q])]); ?>
<?php endif; ?>
