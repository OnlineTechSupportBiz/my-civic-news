# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Show Low, AZ — CivicClerk tenant ``showlowaz``.

Standard CivicClerk tenant; listing/packet logic lives in
``adapters/civicclerk.py``. Council rows carry the ``City Council`` category and
``City Council Regular Meeting`` / ``City Council Special Meeting`` names, so the
shared filter matches them. Cancelled rows are titled ``*CANCELLED* ...`` and
carry no agenda packet (one has a bare ``Notice`` file), so they drop out; the
``Council Retreat`` row is filed under ``City Council`` but its name lacks the
token and is skipped too.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzShowLowAdapter(CivicClerkAdapter):
    platform = "show-low"
    tenant = "showlowaz"
    portal_host = "showlowaz.portal.civicclerk.com"
    api_base = "https://showlowaz.api.civicclerk.com/v1"
