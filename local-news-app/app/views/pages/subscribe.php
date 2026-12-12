<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<div class="narrow">
  <h1 class="page-h1">The newsletter</h1>
  <p class="page-lede">The week in local government, sourced and short. One email a week, one-click unsubscribe.</p>

  <?php if ($done && !empty($confirmed)): ?>
    <div class="notice ok"><b>You are on the list.</b> <?= View::e($email) ?> is confirmed. The next issue lands in your inbox.</div>
  <?php elseif ($done): ?>
    <div class="notice ok"><b>Check your email.</b> We sent a confirmation link to <?= View::e($email) ?>.</div>
  <?php else: ?>
    <?php if ($error): ?><div class="notice bad"><?= View::e($error) ?></div><?php endif; ?>
    <form class="stack" method="post" action="/subscribe">
      <?= Csrf::field() ?>
      <label for="email">Email address</label>
      <input id="email" type="email" name="email" required autocomplete="email" value="<?= View::e($email) ?>">
      <button class="btn btn-primary" type="submit">Subscribe</button>
    </form>
    <p class="fine">We use the address only for this newsletter. Read the <a href="/privacy">privacy policy</a>.</p>
  <?php endif; ?>
</div>
