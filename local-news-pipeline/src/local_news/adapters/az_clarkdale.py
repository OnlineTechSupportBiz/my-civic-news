# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Clarkdale, AZ — CivicClerk tenant ``clarkdaleaz``.

Town form of government: rows carry the ``Town Council`` category with
``Town Council - Regular Meeting`` names, so the shared ``City Council`` token
never matches and ``extra_council_tokens`` supplies ``town council`` instead
(the filter needs the token in both category and name). Commission rows keep
their own categories and stay out.
"""
from __future__ import annotations

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzClarkdaleAdapter(CivicClerkAdapter):
    platform = "clarkdale"
    tenant = "clarkdaleaz"
    portal_host = "clarkdaleaz.portal.civicclerk.com"
    api_base = "https://clarkdaleaz.api.civicclerk.com/v1"
    extra_council_tokens = ("town council",)
