<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** AdminController: route admin. */
final class AdminController extends Controller
{
    public function index(): void
    {
        $user = Auth::requireAdmin();
        $counts = Newsletter::counts();
        $drafts = Newsletter::all();
        $notice = null;
        $error = null;

        if ($_SERVER['REQUEST_METHOD'] === 'POST' && ($_POST['do'] ?? '') === 'testmail') {
            Csrf::check();
            $to = trim((string) ($_POST['to'] ?? ''));
            if (!filter_var($to, FILTER_VALIDATE_EMAIL)) {
                $error = 'Enter a valid address to test with.';
            } else {
                $facts = 'Transport: ' . Config::mailTransport() . ' · Host: ' . Config::smtpHost() . ':'
                    . Config::smtpPort();
                $ok = Mailer::send(
                    $to,
                    'Mail test for ' . Config::siteName(),
                    "Delivery test from " . Config::siteName() . "\n\n" . $facts . "\n",
                    '<p>Delivery test from ' . View::e(Config::siteName()) . '.</p><p>' . View::e($facts) . '</p>'
                );
                if ($ok) {
                    $notice = 'Test accepted by the relay for ' . $to . '.';
                } else {
                    $error = 'The relay refused it. The SMTP transcript is in the server log.';
                }
            }
        }

        View::page('admin', [
            'title' => 'Admin',
            'robots' => 'noindex',
        ], [
            'user' => $user,
            'counts' => $counts,
            'drafts' => $drafts,
            'notice' => $notice,
            'error' => $error,
        ], 'admin');
    }
}
