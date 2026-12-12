<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
View::partial('admin-nav', ['user' => $user]);
?>
<h1 class="page-h1">Newsletters</h1>

<form method="post" action="/admin/newsletters" class="inline-form">
  <?= Csrf::field() ?>
  <button class="btn btn-primary" type="submit" name="source" value="blank">New blank draft</button>
  <button class="btn btn-ghost" type="submit" name="source" value="llm">New draft, then generate</button>
</form>

<?php if (!$drafts): ?>
  <p class="fine">Nothing yet.</p>
<?php else: ?>
  <table class="admin-table">
    <thead><tr><th>Subject</th><th>Source</th><th>Status</th><th>Recipients</th><th>Updated</th></tr></thead>
    <tbody>
    <?php foreach ($drafts as $d): ?>
      <tr>
        <td><a href="/admin/newsletters/<?= (int) $d['id'] ?>"><?= View::e($d['subject'] !== '' ? $d['subject'] : 'Untitled draft') ?></a></td>
        <td><?= View::e($d['source']) ?></td>
        <td><span class="pill <?= $d['status'] === 'sent' ? 'pill-ok' : '' ?>"><?= View::e($d['status']) ?></span></td>
        <td><?= (int) $d['sent_count'] ?></td>
        <td><?= View::e($d['updated_at']) ?></td>
      </tr>
    <?php endforeach; ?>
    </tbody>
  </table>
<?php endif; ?>
