<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;
?>
<nav class="admin-nav">
  <a href="/admin">Dashboard</a>
  <a href="/admin/articles">Articles</a>
  <a href="/admin/newsletters">Newsletters</a>
  <a href="/admin/subscribers">Subscribers</a>
  <a href="/admin/pipeline">Pipeline</a>
  <a href="/logout?csrf=<?= Csrf::token() ?>">Sign out (<?= View::e($user['name']) ?>)</a>
</nav>
