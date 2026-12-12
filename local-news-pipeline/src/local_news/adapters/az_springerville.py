# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Springerville, AZ — towncloud.io agenda portal (tenant ``springerville-az``).

Same platform as Kearny (``az_kearny.py``), different tenant. Springerville
files council rows in upper case (``TOWN COUNCIL REGULAR MEETING``), which the
lower-cased match already handles.
"""
from __future__ import annotations

from local_news.adapters.az_kearny import AzKearnyAdapter


class AzSpringervilleAdapter(AzKearnyAdapter):
    platform = "springerville"
    tenant = "springerville-az"
