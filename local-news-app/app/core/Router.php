<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/**
 * Route table and dispatcher. Patterns take {name} placeholders; a placeholder
 * matches one path segment and arrives at the action as its declared type.
 */
final class Router
{
    /** @var array<int, array{pattern:string, controller:string, action:string}> */
    private array $routes = [];

    public function add(string $path, string $controller, string $action, array $verbs = ['GET', 'POST']): void
    {
        $this->routes[] = [
            'pattern' => '#^' . preg_replace('/\{([a-zA-Z_]+)\}/', '(?P<$1>[^/]+)', rtrim($path, '/') ?: '/') . '/?$#',
            'controller' => $controller,
            'action' => $action,
            'verbs' => $verbs,
        ];
    }

    public function get(string $path, string $controller, string $action): void
    {
        $this->add($path, $controller, $action, ['GET', 'HEAD']);
    }

    /** POST-only route: a GET on it 405s instead of running the action. */
    public function post(string $path, string $controller, string $action): void
    {
        $this->add($path, $controller, $action, ['POST']);
    }

    public function dispatch(string $uri): void
    {
        $path = rtrim((string) (parse_url($uri, PHP_URL_PATH) ?: '/'), '/') ?: '/';
        $verb = strtoupper((string) ($_SERVER['REQUEST_METHOD'] ?? 'GET'));

        foreach ($this->routes as $route) {
            if (!preg_match($route['pattern'], $path, $matches)) {
                continue;
            }
            if (!in_array($verb, $route['verbs'], true)) {
                http_response_code(405);
                header('Allow: ' . implode(', ', $route['verbs']));
                echo '405 Method Not Allowed';
                return;
            }
            $params = array_filter($matches, 'is_string', ARRAY_FILTER_USE_KEY);

            $class = 'MyCivicNews\\' . $route['controller'];
            $action = $route['action'];
            $controller = new $class();

            $method = new \ReflectionMethod($controller, $action);
            $args = [];
            foreach ($method->getParameters() as $i => $param) {
                $raw = $params[$param->getName()] ?? array_values($params)[$i] ?? null;
                $type = (string) ($param->getType() ?? '');
                $args[] = match (true) {
                    $raw === null => $param->allowsNull() ? null : '',
                    $type === 'int' => (int) $raw,
                    default => (string) $raw,
                };
            }

            $controller->{$action}(...$args);
            return;
        }

        (new ErrorsController())->notFound();
    }
}
