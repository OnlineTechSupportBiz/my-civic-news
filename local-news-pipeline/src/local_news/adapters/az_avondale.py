# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Avondale, AZ — CivicClerk tenant ``avondaleaz``.

Standard CivicClerk tenant; all listing/packet logic lives in
``adapters/civicclerk.py``. Verified council categories: ``City Council``
(``City Council Meeting``, ``City Council Work Session``); the subcommittee
rows carry their own ``City Council Subcommittee`` category and are skipped by
the shared filter.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzAvondaleAdapter(CivicClerkAdapter):
    platform = "avondale"
    tenant = "avondaleaz"
    portal_host = "avondaleaz.portal.civicclerk.com"
    api_base = "https://avondaleaz.api.civicclerk.com/v1"
