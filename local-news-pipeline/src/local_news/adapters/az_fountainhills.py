# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Fountain Hills, AZ - CivicClerk tenant ``fountainhillsaz``.

All listing and packet logic lives in ``adapters/civicclerk.py``. The council
category is ``Town Council`` and its rows are ``Town Council Regular Session``,
``Town Council Work Session``, ``Town Council Executive Session`` and
``Town Council Subcommittee A Executive Session``.

The shared filter looks for ``city council`` in both category and name, so this
tenant supplies its own tokens: regular sessions and work sessions are open
meetings and are kept, while Executive Session rows are dropped by the shared
token list along with the subcommittee variant. Body label is Town Council,
since Fountain Hills is a town.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzFountainHillsAdapter(CivicClerkAdapter):
    platform = "fountain-hills"
    tenant = "fountainhillsaz"
    portal_host = "fountainhillsaz.portal.civicclerk.com"
    api_base = "https://fountainhillsaz.api.civicclerk.com/v1"
    extra_council_tokens = ("town council",)
    body_label = "Town Council"
