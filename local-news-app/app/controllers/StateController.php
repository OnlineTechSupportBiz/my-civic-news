<?php
// Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
declare(strict_types=1);
namespace MyCivicNews;

/** StateController: every city covered in one state, each linking to its page. */
final class StateController extends Controller
{
    public function index(string $state): void
    {
        $state = strtolower(trim($state));
        $cities = [];
        try {
            $cities = Articles::citiesForState($state);
        } catch (\Throwable $e) {
            $cities = [];
        }
        if (!$cities) {
            (new ErrorsController())->notFound();
            return;
        }

        $stateName = Articles::stateName($state);
        $total = array_sum(array_map(static fn (array $c): int => (int) $c['stories'], $cities));

        View::page('state', [
            'title' => $stateName . ' cities',
            'description' => 'Every city My Civic News covers in ' . $stateName
                . ', with council decisions, agendas and budgets traced to the public record.',
            'canonical' => Config::siteUrl() . Articles::stateUrl($state),
            'geoRegion' => 'US-' . strtoupper($state),
            'geoPlacename' => $stateName,
        ], [
            'stateName' => $stateName,
            'stateCode' => $state,
            'cities' => $cities,
            'total' => $total,
        ], Articles::stateUrl($state));
    }
}
