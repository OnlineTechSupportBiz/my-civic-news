# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Prescott (CivicClerk) adapter.

Portal: https://prescott-az.portal.civicclerk.com/
API:    https://prescottaz.api.civicclerk.com/v1

Council rows: categoryName == "City Council" with names like
"City Council Voting Meeting" / "City Council Study Session".
Executive Session, Council Subcommittee on Water Issues, Town Hall and
cancellations are dropped.

Shared tenant logic lives in adapters/civicclerk.py.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzPrescottAdapter(CivicClerkAdapter):
    platform = "prescott"
    tenant = "prescottaz"
    portal_host = "prescott-az.portal.civicclerk.com"
    api_base = "https://prescottaz.api.civicclerk.com/v1"
