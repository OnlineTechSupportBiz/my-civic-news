<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<div class="narrow">
  <h1 class="page-h1">Not allowed</h1>
  <p class="page-lede"><?= View::e($reason ?? 'This area needs an admin account.') ?></p>
  <p><a class="btn btn-ghost" href="/">Back to the front page</a></p>
</div>
