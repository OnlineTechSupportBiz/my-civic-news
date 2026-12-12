# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Page, AZ - CivicClerk tenant ``pageaz``.

Plain CivicClerk tenant; listing and packet logic live in
``adapters/civicclerk.py``. The category is ``City Council`` and its rows are
``City Council Regular Meeting`` and ``City Council Special Meeting``, so the
shared ``city council`` token matches both without any extra tokens. Cancelled
rows carry ``- CANCELED`` / ``- Canceled`` and fall out on the shared skip list.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzPageAdapter(CivicClerkAdapter):
    platform = "page"
    tenant = "pageaz"
    portal_host = "pageaz.portal.civicclerk.com"
    api_base = "https://pageaz.api.civicclerk.com/v1"
