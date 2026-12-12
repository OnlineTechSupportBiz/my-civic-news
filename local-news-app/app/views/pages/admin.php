<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
View::partial('admin-nav', ['user' => $user]);
?>
<h1 class="page-h1">Admin</h1>
<div class="stat-row">
  <div class="stat"><b><?= (int) $counts['confirmed'] ?></b><span>confirmed subscribers</span></div>
  <div class="stat"><b><?= (int) $counts['pending'] ?></b><span>awaiting confirmation</span></div>
  <div class="stat"><b><?= (int) $counts['unsubscribed'] ?></b><span>unsubscribed</span></div>
</div>

<?php if ($notice): ?><div class="notice ok"><?= View::e($notice) ?></div><?php endif; ?>
<?php if ($error): ?><div class="notice bad"><?= View::e($error) ?></div><?php endif; ?>

<div class="notice">Newsletter send uses <code>MAIL_TRANSPORT=<?= View::e(Config::mailTransport()) ?></code><?php
  if (Config::mailTransport() === 'log'): ?>. Every mail is only written to <code>mail.log</code><?php endif; ?>.</div>

<h2 class="admin-h2">Test mail</h2>
<form method="post" action="/admin" class="inline-form">
  <?= Csrf::field() ?>
  <input type="hidden" name="do" value="testmail">
  <input name="to" type="email" placeholder="you@example.com" required class="stack-input">
  <button class="btn btn-ghost" type="submit">Send test</button>
</form>
<p class="fine">Sends one message through the configured transport and reports what the relay said.
  DKIM signing is left to the relay; check its dashboard for the signing status and DNS records.</p>

<h2 class="admin-h2">Recent drafts</h2>
<?php if (!$drafts): ?>
  <p class="fine">No newsletters yet. <a href="/admin/newsletters">Write the first one</a>.</p>
<?php else: ?>
  <table class="admin-table">
    <thead><tr><th>Subject</th><th>Status</th><th>Updated</th></tr></thead>
    <tbody>
    <?php foreach (array_slice($drafts, 0, 10) as $d): ?>
      <tr>
        <td><a href="/admin/newsletters/<?= (int) $d['id'] ?>"><?= View::e($d['subject'] !== '' ? $d['subject'] : 'Untitled draft') ?></a></td>
        <td><span class="pill <?= $d['status'] === 'sent' ? 'pill-ok' : '' ?>"><?= View::e($d['status']) ?></span></td>
        <td><?= View::e($d['updated_at']) ?></td>
      </tr>
    <?php endforeach; ?>
    </tbody>
  </table>
<?php endif; ?>
