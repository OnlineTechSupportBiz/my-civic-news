# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Eloy, AZ — CivicClerk tenant ``eloyaz``.

Standard CivicClerk tenant; listing/packet logic lives in
``adapters/civicclerk.py``. Council rows use the ``City Council`` category with
``City Council Meeting`` / ``Special Meeting`` / ``City Council Work Session``
names, so the shared filter matches them. ``Public Notice`` rows (possible
quorums) and ``Planning & Zoning`` rows carry ``agendaId = 0`` and drop out on
the missing-agenda check.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzEloyAdapter(CivicClerkAdapter):
    platform = "eloy"
    tenant = "eloyaz"
    portal_host = "eloyaz.portal.civicclerk.com"
    api_base = "https://eloyaz.api.civicclerk.com/v1"
