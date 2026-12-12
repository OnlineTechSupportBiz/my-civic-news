<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array|null $lead @var array $rail @var array $sections @var array $more */
?>
<section class="search-band">
  <?php View::partial('search-pill', ['stateSel' => '', 'citySel' => '', 'q' => '']); ?>
</section>

<?php if ($lead): ?>
<section class="lead-grid">
  <article class="lead">
    <a class="kicker kicker-lg" href="<?= View::e(Articles::cityUrl($lead)) ?>"><?= View::e(Articles::cityLabel($lead)) ?></a>
    <h1 class="lead-title"><a href="<?= View::e(Articles::articleUrl($lead)) ?>"><?= View::e($lead['headline']) ?></a></h1>
    <p class="lead-meta"><?= View::e(Articles::dateLine($lead['meeting_date'] ?? null, $lead['published_at'] ?? null, $lead['city_timezone'] ?? null)) ?></p>
    <p class="lead-excerpt"><?= View::e(mb_substr((string) $lead['summary'], 0, 260)) ?></p>
    <a class="lead-media" href="<?= View::e(Articles::articleUrl($lead)) ?>" tabindex="-1" aria-hidden="true">
      <?= View::cover((string) $lead['slug'], '', 'lead-img', (string) $lead['city_name'], (string) ($lead['city_slug'] ?? '')) ?>
    </a>
  </article>

  <aside class="rail">
    <p class="rail-head"><span class="live-dot" aria-hidden="true"></span>Right Now</p>
    <ul class="rail-list">
      <?php foreach ($rail as $r): ?>
        <li>
          <a href="<?= View::e(Articles::articleUrl($r)) ?>"><?= View::e($r['headline']) ?></a>
          <span class="rail-meta"><?= View::e(Articles::cityLabel($r)) ?> &middot; <?= View::e(Articles::dateLabel($r['meeting_date'] ?? null, $r['published_at'] ?? null, $r['city_timezone'] ?? null)) ?></span>
        </li>
      <?php endforeach; ?>
    </ul>
    <a class="rail-foot" href="/top-stories">All coverage &rarr;</a>
  </aside>
</section>
<?php endif; ?>

<section class="sponsor-band">
  <div class="sponsor-copy">
    <p class="sponsor-kicker">Sponsorship</p>
    <p class="sponsor-title">This site runs on local sponsors</p>
    <p class="sponsor-text">No paywall, no tracking, no clutter. Sponsors pay for the hours behind every council packet we read, and sponsorship never buys coverage.</p>
  </div>
  <a class="sponsor-cta" href="/sponsors">Become a sponsor &rarr;</a>
</section>

<?php foreach ($sections as $block): ?>
  <section class="sec">
    <?php View::partial('section-head', ['label' => Articles::cityLabel($block['city']), 'more' => Articles::cityUrl($block['city'])]); ?>
    <div class="sec-grid">
      <?php foreach ($block['items'] as $i => $item): ?>
        <?php View::partial('card', ['a' => $item, 'kind' => $i === 0 ? 'grid' : 'list']); ?>
      <?php endforeach; ?>
    </div>
  </section>
<?php endforeach; ?>

<?php if ($nation): ?>
<section class="sec sec-nation">
  <?php View::partial('section-head', ['label' => 'Navajo Nation', 'more' => Articles::cityUrl($nation)]); ?>
  <p class="sec-note">Legislation before the Navajo Nation Council, read from the Office of Legislative Services record.</p>
  <div class="grid grid-3">
    <?php foreach ($nationItems as $n): ?>
      <?php View::partial('card', ['a' => $n, 'kind' => 'grid']); ?>
    <?php endforeach; ?>
  </div>
</section>
<?php endif; ?>

<section class="briefing">
  <div>
    <p class="briefing-title">The civic briefing</p>
    <p class="briefing-copy">Council votes, budgets and the fights in between. Five minutes, free in your inbox.</p>
  </div>
  <a class="briefing-cta" href="/login">Subscribe free &rarr;</a>
</section>

<?php if ($more): ?>
<section class="sec">
  <?php View::partial('section-head', ['label' => 'More stories', 'more' => '/top-stories']); ?>
  <div class="grid grid-3">
    <?php foreach ($more as $m): ?>
      <?php View::partial('card', ['a' => $m, 'kind' => 'grid']); ?>
    <?php endforeach; ?>
  </div>
</section>
<?php endif; ?>
