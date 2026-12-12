<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
View::partial('admin-nav', ['user' => $user]);
?>
<div class="admin-head">
  <h1 class="page-h1"><?= View::e($row['subject'] !== '' ? $row['subject'] : 'Untitled draft') ?></h1>
  <span class="pill <?= $isDraft ? '' : 'pill-ok' ?>"><?= View::e($row['status']) ?></span>
</div>

<?php if ($notice): ?><div class="notice ok"><?= View::e($notice) ?></div><?php endif; ?>
<?php if ($error): ?><div class="notice bad"><?= View::e($error) ?></div><?php endif; ?>

<div class="send-box">
  <h2 class="admin-h2">Resend to an account</h2>
  <p class="fine">Mails this newsletter to a registered account, or to every account, whatever the newsletter's status.
    Addresses that unsubscribed are skipped, the same as a normal send. Login links, confirmations and other
    system mail bypass this and always deliver.</p>
  <?php if (!$accounts): ?>
    <p class="fine">No accounts yet.</p>
  <?php else: ?>
    <form method="post" action="/admin/newsletters/<?= (int) $row['id'] ?>/resend" class="inline-form">
      <?= Csrf::field() ?>
      <select name="to" class="stack-input" aria-label="Account to mail">
        <?php foreach ($accounts as $a): ?>
          <option value="<?= (int) $a['id'] ?>"><?= View::e($a['name'] . ' (' . $a['email'] . ')') ?></option>
        <?php endforeach; ?>
      </select>
      <button class="btn btn-ghost" type="submit">Send to this account</button>
      <label class="fine check"><input type="checkbox" name="force" value="1"> include if unsubscribed</label>
    </form>
    <form method="post" action="/admin/newsletters/<?= (int) $row['id'] ?>/resend" class="inline-form">
      <?= Csrf::field() ?>
      <input type="hidden" name="to" value="all">
      <button class="btn btn-primary" type="submit"
        data-confirm="Resend to all <?= count($accounts) ?> account(s)?">Send to all accounts</button>
      <label class="fine check"><input type="checkbox" name="force" value="1"> include unsubscribed</label>
    </form>
  <?php endif; ?>
</div>

<?php if (!$isDraft): ?>
  <p class="fine">Sent <?= View::e((string) $row['sent_at']) ?> to <?= (int) $row['sent_count'] ?> subscriber(s).</p>
  <p><a class="btn btn-ghost" href="/admin/newsletters/<?= (int) $row['id'] ?>/preview" target="_blank" rel="noopener">Preview as sent</a></p>
<?php else: ?>
  <form method="post" action="/admin/newsletters/<?= (int) $row['id'] ?>" class="stack">
    <?= Csrf::field() ?>
    <label for="subject">Subject</label>
    <input id="subject" name="subject" value="<?= View::e($row['subject']) ?>" maxlength="200">

    <label for="preheader">Preheader <span class="fine">(inbox preview line)</span></label>
    <input id="preheader" name="preheader" value="<?= View::e($row['preheader']) ?>" maxlength="140">

    <label for="body_md">Body (Markdown)</label>
    <textarea id="body_md" name="body_md" rows="22" spellcheck="true"><?= View::e($row['body_md']) ?></textarea>

    <div class="btn-row">
      <button class="btn btn-primary" type="submit" name="do" value="save">Save draft</button>
      <button class="btn btn-ghost" type="submit" name="do" value="generate">Generate with LLM</button>
      <a class="btn btn-ghost" href="/admin/newsletters/<?= (int) $row['id'] ?>/preview" target="_blank" rel="noopener">Preview</a>
      <button class="btn btn-ghost" type="submit" name="do" value="delete"
        data-confirm="Delete this draft?">Delete</button>
    </div>
  </form>

  <div class="send-box">
    <h2 class="admin-h2">Send</h2>
    <p class="fine"><?= (int) $subscribers ?> confirmed subscriber(s). Sends go out one at a time with
      <code>List-Unsubscribe</code>. A draft stays sendable until the last recipient is covered, so a timed-out run resumes.</p>
    <form method="post" action="/admin/newsletters/<?= (int) $row['id'] ?>" class="inline-form">
      <?= Csrf::field() ?>
      <button class="btn btn-primary" type="submit" name="do" value="send"
        data-confirm="Send to all confirmed subscribers?">Send now</button>
    </form>
  </div>
<?php endif; ?>
