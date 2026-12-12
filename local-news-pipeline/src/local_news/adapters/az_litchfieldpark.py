# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Litchfield Park, AZ — CivicClerk tenant ``litchfieldparkaz``.

Standard CivicClerk tenant; listing/packet logic lives in
``adapters/civicclerk.py``. Council rows use the ``City Council`` category with
``City Council Regular Meeting`` / ``City Council Work Study Session`` names, so
the shared filter matches them; board and commission rows carry their own
categories and stay out.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzLitchfieldParkAdapter(CivicClerkAdapter):
    platform = "litchfield-park"
    tenant = "litchfieldparkaz"
    portal_host = "litchfieldparkaz.portal.civicclerk.com"
    api_base = "https://litchfieldparkaz.api.civicclerk.com/v1"
