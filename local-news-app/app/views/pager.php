<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var int $page @var int $pages @var string $base @var array $params */
if (($pages ?? 1) < 2) {
    return;
}
$params = $params ?? [];
$link = static function (int $p) use ($base, $params): string {
    $params['page'] = (string) $p;
    return $base . '?' . http_build_query($params);
};
$window = [1];
for ($i = max(2, $page - 2); $i <= min($pages - 1, $page + 2); $i++) {
    $window[] = $i;
}
$window[] = $pages;
$window = array_values(array_unique($window));
sort($window);
?>
<nav class="pager" aria-label="Pagination">
  <?php if ($page > 1): ?><a class="pager-step" href="<?= View::e($link($page - 1)) ?>" rel="prev">&larr; Prev</a><?php endif; ?>
  <?php $last = 0; foreach ($window as $i): ?>
    <?php if ($last && $i - $last > 1): ?><span class="pager-gap" aria-hidden="true">&hellip;</span><?php endif; ?>
    <a href="<?= View::e($link($i)) ?>"<?= $i === $page ? ' class="is-on" aria-current="page"' : '' ?>><?= $i ?></a>
    <?php $last = $i; ?>
  <?php endforeach; ?>
  <?php if ($page < $pages): ?><a class="pager-step" href="<?= View::e($link($page + 1)) ?>" rel="next">Next &rarr;</a><?php endif; ?>
</nav>
