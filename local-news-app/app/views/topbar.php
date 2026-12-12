<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<div class="topbar">
  <div class="topbar-in">
    <span class="topbar-date"><?= View::e((new \DateTime('now', new \DateTimeZone(Time::forViewing())))->format('l, F j, Y')) ?></span>
    <div class="topbar-right">
      <span class="topbar-edition">US Edition</span>
      <span class="topbar-sep" aria-hidden="true"></span>
      <a class="topbar-rss" href="/rss.xml" aria-label="RSS feed" title="RSS feed">
        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M4 11a9 9 0 0 1 9 9"/><path d="M4 4a16 16 0 0 1 16 16"/><circle cx="5" cy="19" r="2" fill="currentColor" stroke="none"/></svg>
        <span>RSS</span>
      </a>
      <?php if (!empty($user)): ?>
        <a class="topbar-cta topbar-profile" href="/profile" aria-label="Your profile" title="Your profile">
          <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="8" r="3.6"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/></svg>
        </a>
      <?php else: ?>
        <a class="topbar-cta" href="/login">Sign in</a>
      <?php endif; ?>
    </div>
  </div>
</div>
