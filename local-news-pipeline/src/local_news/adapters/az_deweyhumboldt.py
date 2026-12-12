# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Dewey-Humboldt, AZ - CivicClerk (tenant ``dhaz``).

Found through the agenda PDFs indexed for ``dhaz.api.civicclerk.com``; the town's
own site (dhaz.gov, CivicPlus) links to the portal, so the API host is the honest
source.

Category is ``Town Council`` and events are named ``Town Council Meeting``,
``Town Council Special Meeting`` or ``Town Council Special Session``. Two quirks:

* some council meetings are filed under the ``General`` category instead of
  ``Town Council`` (2026-11-05 Special Meeting), so the shared "token in category
  AND name" rule misses them and ``_is_council`` is widened here;
* cancelled meetings carry ``-CANCELLED`` and ``agendaId 0``, which the base
  class already drops.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzDeweyHumboldtAdapter(CivicClerkAdapter):
    platform = "dewey-humboldt"
    tenant = "dhaz"
    portal_host = "dhaz.portal.civicclerk.com"
    api_base = "https://dhaz.api.civicclerk.com/v1"
    extra_council_tokens = ("town council",)
    body_label = "Town Council"

    def _is_council(self, name: str, cat: str) -> bool:
        if super()._is_council(name, cat):
            return True
        # Council business occasionally filed under the General category.
        low_name, low_cat = name.lower(), cat.lower()
        from local_news.adapters.civicclerk import SKIP_TOKENS

        if any(tok in low_name for tok in SKIP_TOKENS):
            return False
        return low_cat == "general" and "town council" in low_name
