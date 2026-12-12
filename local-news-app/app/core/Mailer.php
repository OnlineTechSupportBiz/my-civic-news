<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

use PHPMailer\PHPMailer\PHPMailer;

/**
 * Outbound mail. SMTP by default; `mail` and `log` transports exist for
 * machines with no relay. Every send is also appended to mail.log so a
 * misconfigured relay never loses a sign-in link.
 */
final class Mailer
{
    /** @param array<string,string> $headers extra headers (List-Unsubscribe, …) */
    public static function send(string $to, string $subject, string $text, ?string $html = null, array $headers = []): bool
    {
        $transport = Config::mailTransport();
        self::log($to, $subject, $text, $headers);

        if ($transport === 'log') {
            return true;
        }
        if ($transport === 'smtp' && Config::smtpHost() === '') {
            $transport = 'mail';
        }

        try {
            $mail = new PHPMailer(true);
            $mail->CharSet = 'UTF-8';
            if (Config::mailDebug() > 0) {
                $mail->SMTPDebug = Config::mailDebug();
                $mail->Debugoutput = static function (string $line): void {
                    error_log('smtp: ' . trim($line));
                };
            }

            if ($transport === 'smtp') {
                $mail->isSMTP();
                $mail->Host = Config::smtpHost();
                $mail->Port = Config::smtpPort();
                $mail->Timeout = Config::smtpTimeout();
                $secure = Config::smtpSecure();
                if ($secure !== '') {
                    $mail->SMTPSecure = $secure === 'ssl'
                        ? PHPMailer::ENCRYPTION_SMTPS
                        : PHPMailer::ENCRYPTION_STARTTLS;
                }
                if (Config::smtpUser() !== '') {
                    $mail->SMTPAuth = true;
                    $mail->Username = Config::smtpUser();
                    $mail->Password = Config::smtpPass();
                    if (str_contains(Config::smtpHost(), 'gmail')) {
                        $mail->AuthType = 'XOAUTH2' === Config::env('SMTP_AUTH') ? 'XOAUTH2' : 'LOGIN';
                    }
                }
            } else {
                $mail->isMail();
            }

            $mail->setFrom(Config::mailFrom(), Config::mailFromName());
            $mail->addReplyTo(Config::privacyEmail(), Config::mailFromName());
            $mail->addAddress($to);

            $mail->Subject = $subject;
            $mail->Body = $html ?? nl2br(htmlspecialchars($text, ENT_QUOTES, 'UTF-8'));
            $mail->AltBody = $text;
            $mail->isHTML($html !== null);
            foreach ($headers as $name => $value) {
                $mail->addCustomHeader($name, $value);
            }
            return $mail->send();
        } catch (\Throwable $e) {
            error_log('mail send failed: ' . $e->getMessage());
            return false;
        }
    }

    /** @param array<string,string> $headers */
    private static function log(string $to, string $subject, string $text, array $headers = []): void
    {
        $head = '';
        foreach ($headers as $k => $v) {
            $head .= "$k: $v\n";
        }
        $line = '[' . date('c') . "] $to | $subject\n" . $head . $text . "\n\n";
        @file_put_contents(BASE_PATH . '/mail.log', $line, FILE_APPEND);
    }

    /** True when the configured transport can actually deliver. */
    public static function configured(): bool
    {
        return match (Config::mailTransport()) {
            'smtp' => Config::smtpHost() !== '',
            default => true,
        };
    }
}
