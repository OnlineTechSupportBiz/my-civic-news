<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** AdminNewsletterController: route admin-newsletters. */
final class AdminNewsletterController extends Controller
{
    public function index(): void
    {
        $user = Auth::requireAdmin();

        if ($_SERVER['REQUEST_METHOD'] === 'POST') {
            Csrf::check();
            $new = Newsletter::create(['subject' => 'Untitled draft', 'source' => $_POST['source'] ?? 'manual']);
            header('Location: /admin/newsletters/' . $new, true, 303);
            exit;
        }

        View::page('admin-newsletters', [
            'title' => 'Newsletters',
            'robots' => 'noindex',
        ], ['user' => $user, 'drafts' => Newsletter::all()], 'admin');
    }

    public function edit(int $id, ?string $action): void
    {
        $user = Auth::requireAdmin();
        $row = Newsletter::find((int) $id);
        if (!$row) {
            http_response_code(404);
            View::page('not-found', ['title' => 'No such newsletter'], []);
            return;
        }

        $notice = null;
        $error = null;
        $isDraft = $row['status'] === 'draft';

        if ($action === 'preview') {
            header('Content-Type: text/html; charset=utf-8');
            $tpl = Template::mail('newsletter', [
                'subject' => $row['subject'],
                'preheader' => $row['preheader'],
                'bodyMd' => $row['body_md'],
                'unsubscribe' => Config::siteUrl() . '/unsubscribe?token=SAMPLE',
            ]);
            echo $tpl['html'];
            return;
        }

        /** Material for the drafting model: this week's coverage, newest first. */
        $material = static function (): string {
            $rows = Articles::list(1, 12, null, null, 'published', 'latest')['rows'];
            $out = [];
            foreach ($rows as $r) {
                $out[] = '- [' . $r['city_name'] . '] ' . $r['headline'] . "\n  "
                    . $r['summary'] . "\n  " . Config::siteUrl() . Articles::articleUrl($r);
            }
            return implode("\n\n", $out);
        };

        if ($_SERVER['REQUEST_METHOD'] === 'POST') {
            Csrf::check();
            $do = $action ?? (string) ($_POST['do'] ?? '');
            $caps = ['generate' => 10, 'send' => 10, 'resend' => 30];
            if (isset($caps[$do]) && Throttle::over('newsletter-' . $do, $caps[$do], 3600)) {
                $error = 'That is the hourly cap for ' . $do . '. Try again later.';
                $do = '';
            }

            if ($do === 'save' && $isDraft) {
                Newsletter::save($row['id'], [
                    'subject' => trim((string) ($_POST['subject'] ?? '')),
                    'preheader' => trim((string) ($_POST['preheader'] ?? '')),
                    'body_md' => (string) ($_POST['body_md'] ?? ''),
                ]);
                header('Location: /admin/newsletters/' . $row['id'] . '?saved=1', true, 303);
                exit;
            }

            if ($do === 'generate') {
                try {
                    $system = 'You write the weekly email newsletter for ' . Config::siteName()
                        . ', a local news site covering city and town government. '
                        . 'Write like a good local editor: warm, direct, plain 8th-grade English, short sentences. '
                        . 'Open with one short paragraph that pulls the reader in, then 3 to 5 numbered items, each with a '
                        . 'bolded headline, two or three sentences of what happened and why it matters, and a link on its own line. '
                        . 'Close with one line pointing at the site. '
                        . 'Link every story as a Markdown link with the words "Read the story" as the label. '
                        . 'Use Markdown only: bold, links, numbered lists, no headings above h2, no tables, no images. '
                        . 'Stay strictly inside the supplied stories; invent nothing, and keep numbers exactly as given. '
                        . 'Return the subject line first as "SUBJECT: ...", then "PREHEADER: ..." (max 90 characters), '
                        . 'then a blank line, then the Markdown body.';
                    $raw = Llm::chat($system, "Stories this week:\n\n" . $material());

                    $subject = '';
                    $preheader = '';
                    $body = $raw;
                    if (preg_match('/^SUBJECT:\s*(.+)$/mi', $raw, $m)) {
                        $subject = trim($m[1]);
                    }
                    if (preg_match('/^PREHEADER:\s*(.+)$/mi', $raw, $m)) {
                        $preheader = trim($m[1]);
                    }
                    $body = preg_replace('/^SUBJECT:.*(\R|$)|^PREHEADER:.*(\R|$)/mi', '', $raw) ?? $raw;

                    Newsletter::save($row['id'], [
                        'subject' => $subject !== '' ? $subject : $row['subject'],
                        'preheader' => $preheader,
                        'body_md' => trim($body),
                    ]);
                    Db::pdo()->prepare("UPDATE newsletters SET source='llm' WHERE id=?")->execute([$row['id']]);
                    header('Location: /admin/newsletters/' . $row['id'] . '?generated=1', true, 303);
                    exit;
                } catch (\Throwable $e) {
                    $error = 'The draft failed: ' . $e->getMessage();
                }
            }

            if ($do === 'send' && $isDraft) {
                $res = Newsletter::send($row['id']);
                $notice = 'Sent to ' . $res['sent'] . ' subscriber(s)'
                    . ($res['failed'] > 0 ? ', ' . $res['failed'] . ' failed' : '') . '.';
                $row = Newsletter::find((int) $id) ?: $row;
                $isDraft = $row['status'] === 'draft';
            }

            if ($do === 'resend') {
                $to = (string) ($_POST['to'] ?? '');
                $who = $to === 'all' ? null : (int) $to;
                if (trim((string) $row['body_md']) === '') {
                    $error = 'This newsletter has an empty body.';
                } elseif ($who !== null && Newsletter::account($who) === null) {
                    $error = 'Pick an account, or every account.';
                } else {
                    $res = Newsletter::resendToAccounts((int) $row['id'], $who, isset($_POST['force']));
                    $notice = 'Resent to ' . $res['sent'] . ' account(s)'
                        . ($res['failed'] > 0 ? ', ' . $res['failed'] . ' failed' : '')
                        . ($res['skipped'] > 0 ? ', ' . $res['skipped'] . ' skipped as unsubscribed' : '') . '.';
                    $row = Newsletter::find((int) $id) ?: $row;
                    $isDraft = $row['status'] === 'draft';
                }
            }

            if ($do === 'delete' && $isDraft) {
                Newsletter::delete($row['id']);
                header('Location: /admin/newsletters', true, 303);
                exit;
            }
        }

        if (isset($_GET['saved'])) {
            $notice = 'Draft saved.';
        }
        if (isset($_GET['generated'])) {
            $notice = 'Draft written from this week\'s coverage. Edit before sending.';
        }

        View::page('admin-newsletter', [
            'title' => $row['subject'] !== '' ? $row['subject'] : 'Draft',
            'robots' => 'noindex',
        ], [
            'user' => $user,
            'row' => $row,
            'isDraft' => $isDraft,
            'notice' => $notice,
            'error' => $error,
            'subscribers' => Newsletter::confirmedCount(),
            'accounts' => Newsletter::accounts(),
        ], 'admin');
    }
}
