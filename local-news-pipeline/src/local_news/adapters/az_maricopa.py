# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Legistar adapter (City of Maricopa).

Documents come from the public Calendar.aspx page: one document per council
meeting, the minutes once a meeting has happened and the agenda before it.

The Web API /Matters endpoint is deliberately not used. It returns single
line-items (staff memos, proclamations, ordinances) with no meeting context, and
its ViewReport.ashx links carry Phoenix's GID (485), so the rendered PDF was
another city's 2020 paperwork under a Maricopa date.
"""
from __future__ import annotations

from local_news.adapters.legistar_calendar import LegistarCalendarAdapter


class AzMaricopaAdapter(LegistarCalendarAdapter):
    platform = "maricopa"
    council_tokens = ("city council",)
    skip_tokens = ("executive session", "canceled", "cancelled")
