<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
View::partial('admin-nav', ['user' => $user]);
?>
<h1 class="page-h1">Subscribers</h1>
<p class="fine"><?= (int) $counts['confirmed'] ?> confirmed · <?= (int) $counts['pending'] ?> pending · <?= (int) $counts['unsubscribed'] ?> unsubscribed</p>
<table class="admin-table">
  <thead><tr><th>Email</th><th>Status</th><th>Joined</th><th>Confirmed</th><th>Left</th></tr></thead>
  <tbody>
  <?php foreach ($rows as $r): ?>
    <tr>
      <td><?= View::e($r['email']) ?></td>
      <td><span class="pill <?= $r['status'] === 'confirmed' ? 'pill-ok' : '' ?>"><?= View::e($r['status']) ?></span></td>
      <td><?= View::e($r['created_at']) ?></td>
      <td><?= View::e((string) $r['confirmed_at']) ?></td>
      <td><?= View::e((string) $r['unsubscribed_at']) ?></td>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
