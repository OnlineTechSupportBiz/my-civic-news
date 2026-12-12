<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
/**
 * Front controller. Every request enters here: bootstrap, route table, dispatch.
 * The application lives outside this document root (../local-news-app/app):
 * controllers in app/controllers, models in app/models, views in app/views,
 * framework pieces in app/core. View fragments are underscored files in
 * app/views (root, no prefix) and rendered with View::partial().
 */
namespace MyCivicNews;

// private root: the directory holding app/, composer.json and mail.log
define('BASE_PATH', dirname(__DIR__) . '/local-news-app');

// the web-exposed directory, for anything that has to be written publicly
define('WEB_ROOT', __DIR__);

// every stored instant is UTC; a host php.ini in another zone must not leak in
date_default_timezone_set('UTC');

error_reporting(E_ALL);
ini_set('log_errors', '1');
ini_set('display_errors', '0');

require BASE_PATH . '/app/vendor/autoload.php';

// one namespace, three homes: framework, models, controllers
spl_autoload_register(static function (string $class): void {
    if (!str_starts_with($class, 'MyCivicNews\\')) {
        return;
    }
    $short = substr($class, strlen('MyCivicNews\\'));
    foreach (['app/core', 'app/models', 'app/controllers'] as $dir) {
        $file = BASE_PATH . '/' . $dir . '/' . $short . '.php';
        if (is_file($file)) {
            require $file;
            return;
        }
    }
});

// stack traces and messages on the page only when asked for
$debug = Config::env('APP_DEBUG', '0') === '1';
ini_set('display_errors', $debug ? '1' : '0');

$requestPath = (string) (parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/');

// article responses are cached for a year; the session cookie must not poison them
if (preg_match('#^/[a-z]{2}/[a-z0-9-]+/[a-z0-9-]+$#i', rtrim($requestPath, '/'))) {
    session_cache_limiter('');
}
Security::headers();
Security::startSession();
Auth::loginFromCookie();

$router = new Router();

// static pages
$router->add('/', 'HomeController', 'index');
$router->add('/top-stories', 'TopStoriesController', 'index');
$router->add('/stories', 'TopStoriesController', 'index');
$router->add('/features', 'FeaturesController', 'index');
$router->add('/videos', 'VideosController', 'index');
$router->add('/latest-story', 'LatestController', 'index');
$router->add('/latest', 'LatestController', 'all');
$router->add('/search', 'SearchController', 'index');
$router->add('/search.php', 'SearchController', 'index');
$router->add('/privacy', 'PrivacyController', 'index');
$router->add('/terms', 'TermsController', 'index');
$router->add('/sponsors', 'SponsorsController', 'index');
$router->add('/rss.xml', 'FeedController', 'index');
$router->add('/rss', 'FeedController', 'index');
$router->add('/feed', 'FeedController', 'index');

// accounts
$router->add('/login', 'AuthController', 'login');
$router->add('/register', 'AuthController', 'register');
$router->add('/forgot', 'AuthController', 'forgot');
$router->add('/verify', 'AuthController', 'verify');
$router->add('/logout', 'AuthController', 'logout');
$router->add('/profile', 'ProfileController', 'index');
$router->post('/profile/timezone', 'ProfileController', 'save');
$router->add('/profile/comments', 'ProfileController', 'comments');

// newsletter
$router->add('/subscribe', 'NewsletterController', 'subscribe');
$router->add('/unsubscribe', 'NewsletterController', 'unsubscribe');

// comments
$router->add('/comments/{slug}', 'CommentsController', 'index');
$router->post('/comment', 'CommentsController', 'create');
$router->post('/comment/{id}/edit', 'CommentsController', 'edit');
$router->post('/comment/{id}/delete', 'CommentsController', 'delete');

// admin
$router->add('/admin', 'AdminController', 'index');
$router->add('/admin/articles', 'AdminArticlesController', 'index');
$router->post('/admin/articles/{id}', 'AdminArticlesController', 'save');
$router->post('/admin/articles/{id}/delete', 'AdminArticlesController', 'delete');
$router->add('/admin/subscribers', 'AdminSubscribersController', 'index');
$router->add('/admin/pipeline', 'AdminPipelineController', 'index');
$router->add('/admin/newsletters', 'AdminNewsletterController', 'index');
$router->add('/admin/newsletters/{id}', 'AdminNewsletterController', 'edit');
$router->add('/admin/newsletters/{id}/{action}', 'AdminNewsletterController', 'edit');

// sections and stories last: the segment patterns would swallow fixed paths
$router->add('/{state}', 'StateController', 'index');
$router->add('/{state}/{city}', 'CityController', 'index');
$router->add('/{state}/{city}/{slug}', 'ArticleController', 'show');

try {
    $router->dispatch($requestPath);
} catch (\Throwable $e) {
    error_log('unhandled: ' . $e->getMessage() . ' @ ' . $e->getFile() . ':' . $e->getLine());
    http_response_code(500);
    if ($debug) {
        echo '<h1>Server error</h1><pre>' . View::e($e->getMessage() . "\n" . $e->getTraceAsString()) . '</pre>';
    } else {
        echo '<h1>Server error</h1><p>Something broke on our side. Try again in a moment.</p>';
    }
}
