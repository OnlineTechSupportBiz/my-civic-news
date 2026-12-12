# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Surprise (CivicClerk) adapter.

Portal: https://surpriseaz.portal.civicclerk.com/
API:    https://surpriseaz.api.civicclerk.com/v1

Council rows come through with categoryName "Regular City Council Meeting"
and "Regular City Council Work Session" (the commissions/boards carry their
own categories and are dropped by the base council filter).

Shared tenant logic lives in adapters/civicclerk.py.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzSurpriseAdapter(CivicClerkAdapter):
    platform = "surprise"
    tenant = "surpriseaz"
    portal_host = "surpriseaz.portal.civicclerk.com"
    api_base = "https://surpriseaz.api.civicclerk.com/v1"
