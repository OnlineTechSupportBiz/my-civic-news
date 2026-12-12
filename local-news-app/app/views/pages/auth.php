<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var string $heading @var string $blurb @var string $notice @var string $form */
?>
<section class="auth">
  <h1><?= View::e($heading) ?></h1>
  <p class="auth-blurb"><?= View::e($blurb) ?></p>
  <?php if ($notice !== ''): ?><p class="notice"><?= View::e($notice) ?></p><?php endif; ?>

  <?php if ($form === 'login' || $form === 'forgot'): ?>
    <form method="post" action="<?= $form === 'forgot' ? '/forgot' : '/login' ?>">
      <?= Csrf::field() ?>
      <input type="hidden" name="next" value="<?= View::e((string) ($_SESSION['after_login'] ?? '')) ?>">
      <input class="field" type="email" name="email" placeholder="you@example.com" required>
      <?php if ($form === 'login'): ?>
        <label class="auth-remember">
          <input type="checkbox" name="remember" value="1"> Keep me signed in for 30 days
        </label>
      <?php endif; ?>
      <button class="btn btn-solid" type="submit"><?= $form === 'forgot' ? 'Send reset link' : 'Email me a link' ?></button>
    </form>
  <?php elseif ($form === 'register'): ?>
    <form method="post" action="/register">
      <?= Csrf::field() ?>
      <input class="field" name="name" placeholder="Your name" required>
      <input class="field" type="email" name="email" placeholder="you@example.com" required>
      <button class="btn btn-solid" type="submit">Register &amp; email link</button>
    </form>
  <?php endif; ?>

  <p class="auth-links">
    <?php if ($form === 'done'): ?>
      <a class="btn btn-solid" href="/top-stories">Read the stories</a>
    <?php else: ?>
      <a href="/login">Sign in</a> &middot; <a href="/register">Create account</a> &middot; <a href="/forgot">Forgot password?</a>
    <?php endif; ?>
  </p>
</section>
