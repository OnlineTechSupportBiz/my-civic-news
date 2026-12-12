<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** AuthController: route login. */
final class AuthController extends Controller
{
    public function login(): void
    {
        $next = Security::safeRedirect((string) ($_GET['next'] ?? $_POST['next'] ?? ''));
        $_SESSION['after_login'] = $next;
        $notice = '';
        if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST') {
            $email = filter_var($_POST['email'] ?? '', FILTER_VALIDATE_EMAIL);
            if (!Csrf::valid()) {
                $notice = 'That form went stale. Try again.';
            } elseif (Throttle::over('login', 10, 900)) {
                $notice = 'Too many sign-in attempts from here. Wait a few minutes.';
            } elseif (!$email) {
                $notice = 'Enter a valid email.';
            } else {
                $st = Db::pdo()->prepare('SELECT id,name FROM users WHERE email = ?');
                $st->execute([$email]);
                $user = $st->fetch();
                $sent = false;
                $remember = ($_POST['remember'] ?? '') === '1';
                if ($user) {
                    $sent = Auth::sendMagicLink(
                        $email,
                        Auth::createToken((int) $user['id'], 'login', Config::loginTtlMin()),
                        'login',
                        (string) ($user['name'] ?? ''),
                        $remember
                    );
                }
                $notice = $sent
                    ? 'Check your email for a sign-in link.'
                    : 'The link could not be sent just now. Try again in a minute, or contact us if it keeps failing.';
            }
        }
        View::page('auth', [
            'title' => 'Sign in',
            'description' => 'Sign in to ' . Config::siteName() . ' with a one-time email link.',
            'canonical' => Config::siteUrl() . '/login',
        ], [
            'heading' => 'Sign in',
            'blurb' => 'Passwordless: we email you a one-time link.',
            'notice' => $notice,
            'form' => 'login',
        ], '/login');
    }

    public function logout(): void
    {
        // links carry the token; a foreign link without one leaves the session alone
        $sent = (string) ($_GET['csrf'] ?? $_POST['csrf'] ?? '');
        if ($sent === '' || !hash_equals((string) ($_SESSION['csrf'] ?? ''), $sent)) {
            header('Location: /', true, 303);
            return;
        }
        Auth::forgetRemember();
        $_SESSION = [];
        session_destroy();
        header('Location: /', true, 303);
    }

    public function register(): void
    {
        $notice = '';
        if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST') {
            $email = filter_var($_POST['email'] ?? '', FILTER_VALIDATE_EMAIL);
            $name = mb_substr(trim((string) ($_POST['name'] ?? '')), 0, 80);
            if (!Csrf::valid()) {
                $notice = 'That form went stale. Try again.';
            } elseif (Throttle::over('register', 5, 900)) {
                $notice = 'Too many registrations from here. Wait a few minutes.';
            } elseif (!$email || $name === '') {
                $notice = 'Name and a valid email required.';
            } else {
                try {
                    $pdo = Db::pdo();
                    $st = $pdo->prepare('INSERT INTO users (email,name,is_admin) VALUES (?,?,?)');
                    $st->execute([$email, $name, Auth::isFirstUser() ? 1 : 0]);
                    $id = (int) $pdo->lastInsertId();
                    $raw = Auth::createToken($id, 'login', Config::loginTtlMin());
                    $link = Config::siteUrl() . '/verify?token=' . urlencode($raw) . '&purpose=login';
                    $tpl = Template::mail('register', ['name' => $name, 'link' => $link]);
                    $sent = Mailer::send($email, $tpl['subject'], $tpl['text'], $tpl['html']);
                    $notice = $sent
                        ? 'Account created. Check your email for a sign-in link.'
                        : 'Account created, but the email did not go out. Try signing in to resend, or ask us to check the mail relay.';
                } catch (\PDOException $e) {
                    $notice = 'That email is already registered. Use Sign in.';
                }
            }
        }
        View::page('auth', [
            'title' => 'Create account',
            'description' => 'Create a ' . Config::siteName() . ' account.',
            'canonical' => Config::siteUrl() . '/register',
        ], [
            'heading' => 'Create account',
            'blurb' => 'One form, then a sign-in link by email.',
            'notice' => $notice,
            'form' => 'register',
        ], '/login');
    }

    public function forgot(): void
    {
        $notice = '';
        if (($_SERVER['REQUEST_METHOD'] ?? 'GET') === 'POST') {
            $email = filter_var($_POST['email'] ?? '', FILTER_VALIDATE_EMAIL);
            if (!Csrf::valid()) {
                $notice = 'That form went stale. Try again.';
            } elseif (Throttle::over('forgot', 5, 900)) {
                $notice = 'Too many reset requests from here. Wait a few minutes.';
            } elseif ($email) {
                $st = Db::pdo()->prepare('SELECT id FROM users WHERE email = ?');
                $st->execute([$email]);
                $user = $st->fetch();
                $sent = false;
                if ($user) {
                    $sent = Auth::sendMagicLink($email, Auth::createToken((int) $user['id'], 'reset', Config::resetTtlMin()), 'reset');
                }
                $notice = $sent
                    ? 'If that email has an account, a reset link is on its way.'
                    : 'We could not send just now. Try again in a minute.';
            } else {
                $notice = 'Enter a valid email address.';
            }
        }
        View::page('auth', [
            'title' => 'Forgot password',
            'description' => 'Request a reset link.',
            'canonical' => Config::siteUrl() . '/forgot',
        ], [
            'heading' => 'Forgot password',
            'blurb' => 'We will email a link to reset it.',
            'notice' => $notice,
            'form' => 'forgot',
        ], '/login');
    }

    public function verify(): void
    {
        $token = (string) ($_GET['token'] ?? '');
        $purpose = ($_GET['purpose'] ?? 'login') === 'reset' ? 'reset' : 'login';
        $user = $token !== '' ? Auth::consumeToken($token, $purpose) : null;
        if ($user) {
            $_SESSION['user_id'] = (int) $user['id'];
            session_regenerate_id(true);
            if (($_GET['remember'] ?? '') === '1') {
                Auth::remember((int) $user['id']);
            }
            $next = Security::safeRedirect((string) ($_SESSION['after_login'] ?? ''));
            unset($_SESSION['after_login']);
            if ($next !== '') {
                header('Location: ' . $next, true, 303);
                exit;
            }
        }
        View::page('auth', [
            'title' => $user ? 'Signed in' : 'Link invalid',
            'description' => 'One-time sign-in link.',
            'canonical' => Config::siteUrl() . '/verify',
        ], [
            'heading' => $user ? 'Welcome, ' . $user['name'] : 'Link invalid or expired',
            'blurb' => $user ? 'You are signed in.' : 'Request a new link from the sign-in page.',
            'notice' => '',
            'form' => $user ? 'done' : 'login',
        ], '/login');
    }
}
