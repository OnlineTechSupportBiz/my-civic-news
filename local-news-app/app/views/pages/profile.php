<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $user @var string $memberSince @var int $commentedCount
 *  @var array<string,string> $zones @var bool $saved @var bool $error */
?>
<section class="profile">
  <h1>Your profile</h1>
  <dl class="profile-facts">
    <dt>Name</dt><dd><?= View::e($user['name']) ?></dd>
    <dt>Email</dt><dd><?= View::e($user['email']) ?></dd>
    <dt>Member since</dt><dd><?= View::e($memberSince) ?></dd>
  </dl>

  <h2 class="admin-h2">Your timezone</h2>
  <p class="profile-note">Comment times appear in this zone. Dates printed on a story stay in the timezone of the
    city that published the document.</p>
  <?php if ($saved): ?><p class="notice">Timezone saved.</p><?php endif; ?>
  <?php if ($error): ?><p class="notice notice-warn">Pick a zone from the list.</p><?php endif; ?>
  <form method="post" action="/profile/timezone" class="inline-form">
    <?= Csrf::field() ?>
    <select name="timezone" class="stack-input" aria-label="Your timezone">
      <option value=""<?= ($user['timezone'] ?? '') === '' || ($user['timezone'] ?? null) === null ? ' selected' : '' ?>>Use each city's own timezone</option>
      <?php foreach ($zones as $zone => $label): ?>
        <option value="<?= View::e($zone) ?>"<?= ($user['timezone'] ?? '') === $zone ? ' selected' : '' ?>><?= View::e($label) ?></option>
      <?php endforeach; ?>
    </select>
    <button class="btn btn-ghost" type="submit">Save</button>
  </form>

  <p class="profile-actions">
    <a class="btn btn-ghost" href="/profile/comments">Stories you commented on<?= $commentedCount > 0 ? ' (' . (int) $commentedCount . ')' : '' ?></a>
    <?php if ((int) $user['is_admin'] === 1): ?><a class="btn btn-ghost" href="/admin">Admin</a><?php endif; ?>
    <a class="btn btn-solid" href="/logout?csrf=<?= Csrf::token() ?>">Sign out</a>
  </p>
  <p class="profile-note">Signing out drops this browser's 30-day cookie. Links you have already clicked stay single-use.</p>
</section>
