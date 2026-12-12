<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var string $label  @var string|null $more */
?>
<h2 class="sec-head"><span class="sec-dot" aria-hidden="true"></span><?= View::e($label) ?>
  <?php if (!empty($more)): ?><a class="sec-more" href="<?= View::e($more) ?>">More coverage &rarr;</a><?php endif; ?>
</h2>
