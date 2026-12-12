<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $article @var array $urls @var string $primary @var array $related */
?>
<article class="story">
  <header class="story-head">
    <a class="kicker kicker-lg" href="<?= View::e(Articles::cityUrl($article)) ?>"><?= View::e(Articles::cityLabel($article)) ?></a>
    <h1><?= View::e($article['headline']) ?></h1>
    <p class="story-standfirst"><?= View::e(Markdown::dateConvert((string) $article['summary'])) ?></p>
    <p class="story-meta"><?= View::e(Articles::dateLine($article['meeting_date'] ?? null, $article['published_at'] ?? null, $article['city_timezone'] ?? null)) ?>
      <?php if (!empty($article['body_name'])): ?><span class="dot" aria-hidden="true">&middot;</span><?= View::e($article['body_name']) ?><?php endif; ?></p>
  </header>
  <div class="story-body">
    <?= Markdown::render((string) $article['body']) ?>
  </div>
  <?php if ($primary !== ''): ?>
    <p class="story-source">Read the original document: <a href="<?= View::e($primary) ?>" target="_blank" rel="noopener">source &rarr;</a></p>
  <?php endif; ?>
  <?php if (count($urls) > 1): ?>
    <section class="story-sources">
      <?php View::partial('section-head', ['label' => 'Source documents', 'more' => null]); ?>
      <ul>
        <?php foreach ($urls as $u): ?>
          <?php if ($u['url'] === $primary) { continue; } ?>
          <li><a href="<?= View::e($u['url']) ?>" target="_blank" rel="noopener"><?= View::e($u['label'] ?: ($u['kind'] === 'report' ? 'Related report' : 'Reference')) ?></a></li>
        <?php endforeach; ?>
      </ul>
    </section>
  <?php endif; ?>
  <?php View::partial('share', ['article' => $article]); ?>
</article>

<section class="cmt-sec" id="comments-section" data-slug="<?= View::e((string) $article['slug']) ?>">
  <p class="fine">Loading comments…</p>
  <noscript><p class="fine"><a href="/comments/<?= View::e((string) $article['slug']) ?>">Show comments</a></p></noscript>
</section>

<?php if ($related): ?>
<section class="sec">
  <?php View::partial('section-head', ['label' => 'More from ' . Articles::cityLabel($article), 'more' => Articles::cityUrl($article)]); ?>
  <div class="grid grid-3">
    <?php foreach ($related as $r): ?>
      <?php View::partial('card', ['a' => $r, 'kind' => 'grid']); ?>
    <?php endforeach; ?>
  </div>
</section>
<?php endif; ?>
