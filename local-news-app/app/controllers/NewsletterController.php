<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** NewsletterController: route subscribe. */
final class NewsletterController extends Controller
{
    public function subscribe(): void
    {
        $done = false;
        $error = null;
        $email = '';
        $token = (string) ($_GET['token'] ?? '');

        if ($token !== '') {
            $ok = Newsletter::confirm($token);
            if ($ok) {
                View::page('subscribe', [
                    'title' => 'You are subscribed',
                    'robots' => 'noindex',
                ], ['done' => true, 'error' => null, 'email' => $ok['email'], 'confirmed' => true]);
                return;
            }
            $error = 'That confirmation link has expired or was already used. Enter your address again.';
        }

        if ($_SERVER['REQUEST_METHOD'] === 'POST') {
            $email = strtolower(trim((string) ($_POST['email'] ?? '')));
            if (!Csrf::valid()) {
                $error = 'That form went stale. Try again.';
            } elseif (Throttle::over('subscribe', 5, 900)) {
                $error = 'Too many sign-ups from here. Wait a few minutes.';
            } elseif (!filter_var($email, FILTER_VALIDATE_EMAIL) || strlen($email) > 190) {
                $error = 'That email address does not look right.';
            } else {
                $row = Newsletter::subscribe($email, (Security::clientIp() ?: null));
                $link = Config::siteUrl() . '/subscribe?token=' . $row['token'];
                $unsub = Config::siteUrl() . '/unsubscribe?token=' . $row['token'];
                $tpl = Template::mail('newsletter-confirm', ['link' => $link, 'unsubscribe' => $unsub]);
                $sent = Mailer::send($email, $tpl['subject'], $tpl['text'], $tpl['html'], [
                    'List-Unsubscribe' => '<' . $unsub . '>, <mailto:' . Config::mailFrom() . '?subject=unsubscribe>',
                    'List-Unsubscribe-Post' => 'List-Unsubscribe=One-Click',
                ]);
                $done = $sent;
                if (!$sent) {
                    $error = 'We could not send the confirmation email just now. Try again in a minute.';
                }
            }
        }

        View::page('subscribe', [
            'title' => 'Newsletter',
            'description' => 'Get ' . Config::siteName() . ' by email. The week in local government, sourced and short.',
            'canonical' => Config::siteUrl() . '/subscribe',
        ], ['done' => $done, 'error' => $error, 'email' => $email, 'confirmed' => false]);
    }

    public function unsubscribe(): void
    {
        // One-click POST from mail clients carries no token in the body: Gmail posts to
        // the List-Unsubscribe URL, so the token rides on the query string either way.
        $token = (string) ($_GET['token'] ?? $_POST['token'] ?? '');
        // idempotent and one indexed row: always process, so a scanner or a retry
        // never costs a real reader their unsubscribe
        $row = $token !== '' ? Newsletter::unsubscribe($token) : null;

        View::page('unsubscribe', [
            'title' => 'Unsubscribe',
            'robots' => 'noindex',
        ], ['email' => $row['email'] ?? null, 'token' => $token]);
    }
}
