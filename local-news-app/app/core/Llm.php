<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** Minimal chat completion client for drafting. */
final class Llm
{
    public static function configured(): bool
    {
        return (string) Config::env('LLM_BASE_URL', '') !== '';
    }

    public static function baseUrl(): string
    {
        return rtrim((string) Config::env('LLM_BASE_URL', 'http://localhost:4000/v1'), '/');
    }

    /**
     * @return string raw assistant text
     * @throws \RuntimeException
     */
    public static function chat(string $system, string $user, int $timeout = 180): string
    {
        $payload = [
            'model' => (string) Config::env('LLM_MODEL', 'deepseek-v4.1-flash-abliterated'),
            'temperature' => 0.4,
            'max_tokens' => (int) Config::env('LLM_OUTPUT_TOKENS', '8192'),
            'messages' => [
                ['role' => 'system', 'content' => $system],
                ['role' => 'user', 'content' => $user],
            ],
        ];

        $headers = ['Content-Type: application/json'];
        $key = (string) Config::env('LLM_API_KEY', '');
        if ($key !== '') {
            $headers[] = 'Authorization: Bearer ' . $key;
        }

        $ch = curl_init(self::baseUrl() . '/chat/completions');
        curl_setopt_array($ch, [
            CURLOPT_POST => true,
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_TIMEOUT => $timeout,
            CURLOPT_FOLLOWLOCATION => false,
            CURLOPT_SSL_VERIFYPEER => true,
            CURLOPT_PROTOCOLS => CURLPROTO_HTTP | CURLPROTO_HTTPS,
            CURLOPT_HTTPHEADER => $headers,
            CURLOPT_POSTFIELDS => json_encode($payload, JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE),
        ]);
        $raw = curl_exec($ch);
        $code = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
        $err = curl_error($ch);
        curl_close($ch);

        if ($raw === false) {
            throw new \RuntimeException('LLM request failed: ' . $err);
        }
        if ($code !== 200) {
            throw new \RuntimeException('LLM returned HTTP ' . $code . ': ' . substr((string) $raw, 0, 300));
        }
        $json = json_decode((string) $raw, true);
        $text = $json['choices'][0]['message']['content'] ?? null;
        if (!is_string($text) || trim($text) === '') {
            throw new \RuntimeException('LLM returned no content');
        }
        return trim($text);
    }
}
