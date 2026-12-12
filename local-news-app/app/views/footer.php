<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<footer class="site-foot">
  <div class="foot-in">
    <div class="foot-brand">
      <img src="/assets/images/logo-320.png" alt="<?= View::e(Config::siteName()) ?> badge" width="132" height="132">
    </div>
    <div class="foot-right">
      <p class="foot-name"><?= View::e(Config::siteName()) ?></p>
      <p class="foot-tag"><?= View::e(Config::siteSubtitle()) ?>. Every story traced to a public document.</p>
      <nav class="foot-links" aria-label="Footer">
        <a href="/top-stories">Top stories</a>
        <a href="/features">Features</a>
        <a href="/videos">Video</a>
        <a href="/search">Search</a>
        <?php if (empty($user)): ?>
          <a href="/login">Sign in</a>
        <?php endif; ?>
        <a href="/subscribe">Newsletter</a>
        <a href="/sponsors">Sponsors</a>
        <a href="/terms">Terms of service</a>
        <a href="/privacy">Privacy policy</a>
      </nav>
      <p class="foot-base">&copy; <?= date('Y') ?> <?= View::e(Config::siteName()) ?>. Content is drawn from public meeting records and provided for informational purposes only. It does not constitute legal advice.</p>
    </div>
  </div>
</footer>
