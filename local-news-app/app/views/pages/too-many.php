<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
/** @var string $retry */
?>
<header class="page-head">
  <h1>You&rsquo;re searching fast</h1>
  <p class="page-blurb">Search takes 40 lookups a minute per reader. It reopens in
    <?= (int) ($retry ?? 1) ?> <?= (int) ($retry ?? 1) === 1 ? 'second' : 'seconds' ?>.</p>
  <p><a class="btn btn-solid" href="/">Back to the front page</a></p>
</header>
