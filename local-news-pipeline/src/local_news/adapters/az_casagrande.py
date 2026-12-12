# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Casa Grande (CivicClerk) adapter.

Portal: https://casagrandeaz.portal.civicclerk.com/
API:    https://casagrandeaz.api.civicclerk.com/v1

Council categories are "City Council Regular" (which also carries the
Study Session and Special Meeting rows), so a plain "city council" match on
both category and name is enough; boards and commissions fall out on the
base skip tokens (advisory/board/commission).

The city also publishes a legacy AgendaQuick/Destiny board (id=22724) and a
Laserfiche document center — official packets are the CivicClerk ones.

Shared tenant logic lives in adapters/civicclerk.py.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzCasaGrandeAdapter(CivicClerkAdapter):
    platform = "casa-grande"
    tenant = "casagrandeaz"
    portal_host = "casagrandeaz.portal.civicclerk.com"
    api_base = "https://casagrandeaz.api.civicclerk.com/v1"
