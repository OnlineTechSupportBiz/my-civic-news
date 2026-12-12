<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var array $article @var array $list @var int $count @var ?array $user */
$canDelete = static fn(array $c): bool => !empty($user) && ((int) $c['user_id'] === (int) $user['id'] || (int) ($user['is_admin'] ?? 0) === 1);
?>
<h2 class="cmt-h2" id="comments"><?= $count === 1 ? '1 comment' : $count . ' comments' ?></h2>

<?php if (!$user): ?>
  <p class="cmt-signin"><a href="/login?next=<?= View::e(rawurlencode(Articles::articleUrl($article))) ?>">Sign in</a> to join the conversation.</p>
<?php else: ?>
  <form class="cmt-form" id="cmt-form" method="post" action="/comment">
    <?= Csrf::field() ?>
    <input type="hidden" name="article_id" value="<?= (int) $article['id'] ?>">
    <input type="hidden" name="slug" value="<?= View::e((string) $article['slug']) ?>">
    <input type="hidden" name="parent_id" id="cmt-parent" value="">
    <input type="text" name="website" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">
    <div class="cmt-replying" id="cmt-replying" hidden>
      Replying to <b id="cmt-replying-name"></b>
      <button type="button" class="cmt-link" id="cmt-cancel">Cancel</button>
    </div>
    <label class="sr-only" for="cmt-body">Your comment</label>
    <textarea id="cmt-body" name="body" rows="4" maxlength="<?= Comments::MAX ?>" required
      placeholder="Add to the story. Facts and figures welcome."></textarea>
    <div class="cmt-actions">
      <p class="cmt-error" id="cmt-error" role="alert"></p>
      <button class="btn btn-primary" type="submit">Post comment</button>
    </div>
  </form>
<?php endif; ?>

<?php if (!$list): ?>
  <p class="fine cmt-empty">No comments yet. Be the first.</p>
<?php else: ?>
  <ol class="cmt-list">
    <?php foreach ($list as $c): ?>
      <li class="cmt" id="c<?= (int) $c['id'] ?>">
        <?php [$iso, $when] = Comments::when($c['created_at'], $c['city_timezone'] ?? null); ?>
        <p class="cmt-meta"><b><?= View::e($c['name']) ?></b>
          <time datetime="<?= View::e($iso) ?>"><?= View::e($when) ?></time>
          <?php if (!empty($c['edited_at'])): ?><span class="cmt-edited">(edited)</span><?php endif; ?></p>
        <div class="cmt-body"><?= nl2br(View::e($c['body'])) ?></div>
        <p class="cmt-tools">
          <?php if ($user): ?>
            <button type="button" class="cmt-link cmt-reply" data-id="<?= (int) $c['id'] ?>" data-name="<?= View::e($c['name']) ?>">Reply</button>
          <?php endif; ?>
          <?php if ($canDelete($c)): ?>
            <button type="button" class="cmt-link cmt-edit" data-id="<?= (int) $c['id'] ?>">Edit</button>
            <button type="button" class="cmt-link cmt-del" data-id="<?= (int) $c['id'] ?>">Delete</button>
          <?php endif; ?>
        </p>
        <?php if ($c['replies']): ?>
          <ol class="cmt-replies">
            <?php foreach ($c['replies'] as $r): ?>
              <li class="cmt" id="c<?= (int) $r['id'] ?>">
                <?php [$iso2, $when2] = Comments::when($r['created_at'], $r['city_timezone'] ?? null); ?>
                <p class="cmt-meta"><b><?= View::e($r['name']) ?></b>
                  <time datetime="<?= View::e($iso2) ?>"><?= View::e($when2) ?></time>
                  <?php if (!empty($r['edited_at'])): ?><span class="cmt-edited">(edited)</span><?php endif; ?></p>
                <div class="cmt-body"><?= nl2br(View::e($r['body'])) ?></div>
                <p class="cmt-tools">
                  <?php if ($user): ?>
                    <button type="button" class="cmt-link cmt-reply" data-id="<?= (int) $r['id'] ?>" data-name="<?= View::e($r['name']) ?>">Reply</button>
                  <?php endif; ?>
                  <?php if ($canDelete($r)): ?>
                    <button type="button" class="cmt-link cmt-edit" data-id="<?= (int) $r['id'] ?>">Edit</button>
                    <button type="button" class="cmt-link cmt-del" data-id="<?= (int) $r['id'] ?>">Delete</button>
                  <?php endif; ?>
                </p>
              </li>
            <?php endforeach; ?>
          </ol>
        <?php endif; ?>
      </li>
    <?php endforeach; ?>
  </ol>
<?php endif; ?>
