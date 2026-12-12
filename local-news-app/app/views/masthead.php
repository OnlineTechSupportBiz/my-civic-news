<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var string $active  @var array|null $user */
$nav = [
    '/' => 'Home',
    '/top-stories' => 'Top Stories',
    '/features' => 'Features',
    '/videos' => 'Video',
];
?>
<header class="masthead">
  <div class="masthead-in">
    <a class="brand" href="/">
      <img src="/assets/images/logo-320.png" alt="<?= View::e(Config::siteName()) ?> badge" width="56" height="56">
      <span class="brand-text">
        <span class="brand-name"><?= View::e(Config::siteName()) ?></span>
        <span class="brand-sub"><?= View::e(Config::siteSubtitle()) ?></span>
      </span>
    </a>
    <button class="mcn-burger" aria-expanded="false" aria-controls="mobileNav" aria-label="Open menu">
      <span class="mcn-burger__ico" aria-hidden="true"><span></span><span></span><span></span></span>
    </button>
    <nav class="nav" id="mobileNav" aria-label="Sections">
      <ul>
        <?php foreach ($nav as $href => $label): ?>
          <li><a href="<?= View::e($href) ?>"<?= $active === $href ? ' class="is-on" aria-current="page"' : '' ?>><?= View::e($label) ?></a></li>
        <?php endforeach; ?>
      </ul>
      <?php if (!empty($user)): ?>
        <div class="nav-actions">
          <?php if ((int) ($user['is_admin'] ?? 0) === 1): ?>
            <a class="btn btn-ghost" href="/admin">Admin</a>
          <?php endif; ?>
          <a class="btn btn-ghost" href="/profile"><?= View::e($user['name']) ?></a>
        </div>
      <?php endif; ?>
    </nav>
  </div>
</header>
