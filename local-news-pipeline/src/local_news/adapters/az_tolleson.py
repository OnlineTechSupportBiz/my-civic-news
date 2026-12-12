# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Tolleson, AZ — CivicClerk tenant ``tollesonaz``.

Standard CivicClerk tenant; listing/packet logic lives in
``adapters/civicclerk.py``. Council rows carry the ``City Council`` category and
``City Council Meeting`` names, so the shared filter applies unchanged; the
``General``-category ``City Council Advancement Session`` rows are not matched
and stay out of the pipeline.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzTollesonAdapter(CivicClerkAdapter):
    platform = "tolleson"
    tenant = "tollesonaz"
    portal_host = "tollesonaz.portal.civicclerk.com"
    api_base = "https://tollesonaz.api.civicclerk.com/v1"
