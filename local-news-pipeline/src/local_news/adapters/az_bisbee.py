# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Bisbee, AZ — CivicEngage AgendaCenter adapter.

Source: https://www.bisbeeaz.gov/AgendaCenter
Links: /AgendaCenter/ViewFile/Agenda/_MMDDYYYY-NNN (PDF)

Bisbee names its rows ``Regular Session of Mayor and Council`` /
``Special Session of Mayor and Council``, differs from Benson's ``... Meeting``
wording, so only the COUNCIL tuple is overridden. Everything else (date from the
file id, dedupe, direct PDF fetch) is inherited.
"""
from __future__ import annotations

from local_news.adapters.az_benson import AzBensonAdapter


class AzBisbeeAdapter(AzBensonAdapter):
    platform = "bisbee"

    COUNCIL = ("regular session", "special session")
