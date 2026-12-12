<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var string $stateSel @var string $citySel @var string $q */
$states = Articles::states();
$cityList = $stateSel !== '' ? Articles::citiesByState($stateSel) : [];
if (!$cityList) {
    $stateSel = $states[0] ?? '';
    $cityList = $stateSel !== '' ? Articles::citiesByState($stateSel) : [];
}
?>
<form class="search-pill" role="search" action="/search" method="get" data-cities='<?= View::e(json_encode((static function (array $states): array {
    $out = [];
    foreach ($states as $s) {
        $out[$s] = Articles::citiesByState($s);
    }
    return $out;
})($states), JSON_UNESCAPED_SLASHES | JSON_HEX_APOS | JSON_HEX_QUOT)) ?>'>
  <label class="sr-only" for="search-state">State</label>
  <select id="search-state" name="state" data-state required>
    <?php foreach ($states as $s): ?>
      <option value="<?= View::e($s) ?>"<?= $s === $stateSel ? ' selected' : '' ?>><?= View::e(strtoupper($s)) ?></option>
    <?php endforeach; ?>
  </select>
  <label class="sr-only" for="search-city">City</label>
  <select id="search-city" name="city" data-city>
    <option value=""<?= $citySel === '' ? ' selected' : '' ?>>All cities</option>
    <?php foreach ($cityList as $c): ?>
      <option value="<?= View::e($c['slug']) ?>"<?= $c['slug'] === $citySel ? ' selected' : '' ?>><?= View::e($c['name']) ?></option>
    <?php endforeach; ?>
  </select>
  <input type="search" name="q" value="<?= View::e($q ?? '') ?>" placeholder="Search stories, &quot;exact phrase&quot; in quotes" aria-label="Search stories">
  <button class="btn btn-solid" type="submit">Search</button>
</form>
