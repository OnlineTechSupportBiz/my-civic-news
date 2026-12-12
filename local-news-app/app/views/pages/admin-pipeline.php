<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
View::partial('admin-nav', ['user' => $user]);

$fmt = static function (?string $ts): string {
    if ($ts === null || $ts === '') {
        return 'never';
    }
    $shown = Time::instant($ts, null, 'M j, Y g:i a');
    return $shown !== '' ? $shown : $ts;
};
$ago = static function (?string $ts): string {
    if ($ts === null || $ts === '') {
        return 'never';
    }
    $t = strtotime($ts);
    if (!$t) {
        return $ts;
    }
    $mins = (int) floor((time() - $t) / 60);
    if ($mins < 1) { return 'just now'; }
    if ($mins < 60) { return $mins . ' min ago'; }
    $hours = (int) floor($mins / 60);
    if ($hours < 24) { return $hours . ' h ago'; }
    $days = (int) floor($hours / 24);
    return $days . ' d ago';
};
?>
<h1 class="page-h1">Pipeline runs</h1>

<div class="stat-row">
  <div class="stat"><b><?= (int) ($totals['runs_recent'] ?? 0) ?></b><span>runs, last <?= (int) $days ?>d</span></div>
  <div class="stat"><b><?= (int) ($totals['errors_recent'] ?? 0) ?></b><span>errors, last <?= (int) $days ?>d</span></div>
  <div class="stat"><b><?= (int) ($totals['cities_enabled'] ?? 0) ?>/<?= (int) ($totals['cities_total'] ?? 0) ?></b><span>cities enabled</span></div>
  <div class="stat"><b><?= (int) ($totals['articles'] ?? 0) ?></b><span>articles stored</span></div>
  <div class="stat"><b><?= (int) ($totals['articles_recent'] ?? 0) ?></b><span>articles, last <?= (int) $days ?>d</span></div>
</div>

<p class="fine">Last run anywhere: <?= View::e($fmt($totals['last_run'] ?? null)) ?> (<?= View::e($ago($totals['last_run'] ?? null)) ?>).
  Times are UTC in the database and shown in your profile timezone.</p>

<nav class="admin-nav">
  <?php foreach ([1 => '24 hours', 7 => '7 days', 30 => '30 days', 90 => '90 days'] as $d => $label): ?>
    <a href="/admin/pipeline?days=<?= (int) $d ?>"<?= $d === (int) $days ? ' aria-current="page"' : '' ?>><?= View::e($label) ?></a>
  <?php endforeach; ?>
</nav>

<?php if ($flagged): ?>
<h2 class="admin-h2">Needs attention (<?= count($flagged) ?>)</h2>
<table class="admin-table">
  <thead><tr><th>City</th><th>Runs</th><th>Errors</th><th>Last run</th><th>Last error</th></tr></thead>
  <tbody>
  <?php foreach ($flagged as $row): ?>
    <tr>
      <td><a href="/az/<?= View::e($row['slug']) ?>"><?= View::e($row['name']) ?></a></td>
      <td><?= (int) $row['runs_recent'] ?></td>
      <td><?= (int) $row['errors_recent'] ?></td>
      <td><?= View::e($ago($row['last_run'])) ?></td>
      <td class="fine"><?= View::e(mb_substr((string) ($row['last_error'] ?? ''), 0, 160)) ?></td>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
<?php endif; ?>

<?php if ($never_run): ?>
<p class="notice">Enabled but never run: <?php
  $names = array_map(static fn (array $r): string => $r['name'], $never_run);
  echo View::e(implode(', ', $names)); ?>.</p>
<?php endif; ?>

<h2 class="admin-h2">Every city</h2>
<table class="admin-table">
  <thead>
    <tr>
      <th>City</th><th>County</th><th>Runs</th><th>Errors</th><th>Last run</th>
      <th>Articles</th><th>Last <?= (int) $days ?>d</th><th>Last meeting</th><th>Last article</th>
    </tr>
  </thead>
  <tbody>
  <?php foreach ($cities as $row): ?>
    <tr>
      <td>
        <a href="/az/<?= View::e($row['slug']) ?>"><?= View::e($row['name']) ?></a>
        <?php if ((int) $row['enabled'] !== 1): ?><span class="pill">off</span><?php endif; ?>
      </td>
      <td class="fine"><?= View::e((string) ($row['county'] ?? '')) ?></td>
      <td><?= (int) $row['runs_recent'] ?></td>
      <td><?php $errs = (int) $row['errors_recent']; ?>
        <?php if ($errs > 0): ?><span class="pill"><?= $errs ?></span><?php else: ?>0<?php endif; ?></td>
      <td><?= View::e($ago($row['last_run'])) ?></td>
      <td><?= (int) $row['articles'] ?></td>
      <td><?= (int) $row['articles_recent'] ?></td>
      <td class="fine"><?= View::e((string) ($row['last_meeting'] ?? '-')) ?></td>
      <td class="fine"><?= View::e($ago($row['last_published'])) ?></td>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>

<h2 class="admin-h2">Recent runs</h2>
<table class="admin-table">
  <thead><tr><th>Started</th><th>City</th><th>Stage</th><th>Status</th><th>Note</th></tr></thead>
  <tbody>
  <?php foreach ($recent as $run): ?>
    <tr>
      <td class="fine"><?= View::e($fmt($run['started_at'])) ?></td>
      <td><?= View::e((string) ($run['city_name'] ?? 'unknown')) ?></td>
      <td><?= View::e((string) $run['stage']) ?></td>
      <td><span class="pill <?= $run['status'] === 'ok' ? 'pill-ok' : '' ?>"><?= View::e((string) $run['status']) ?></span></td>
      <td class="fine"><?= View::e(mb_substr((string) ($run['error'] ?? ''), 0, 140)) ?></td>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
