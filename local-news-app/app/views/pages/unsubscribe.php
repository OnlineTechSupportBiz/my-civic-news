<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<div class="narrow">
  <h1 class="page-h1">Unsubscribe</h1>
  <?php if ($email): ?>
    <div class="notice ok"><b><?= View::e($email) ?></b> is off the list. No more newsletter emails.</div>
    <p class="fine">Subscribed by accident? <a href="/subscribe">Sign up again</a>. It takes one click.</p>
  <?php elseif ($token !== ''): ?>
    <div class="notice bad">That link is not recognised. It may belong to an address that already left.</div>
  <?php else: ?>
    <p class="page-lede">Open the unsubscribe link from any issue, or use the form on the <a href="/subscribe">newsletter page</a>.</p>
  <?php endif; ?>
</div>
