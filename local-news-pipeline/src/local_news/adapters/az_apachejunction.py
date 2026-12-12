# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Legistar adapter (City of Apache Junction).

Same calendar-driven scrape as Maricopa: one document per council meeting, the
minutes for meetings that have happened and the agenda for upcoming ones.

The Web API /Matters endpoint is not used. It returns single line-items with no
meeting context, and its ViewReport.ashx links carry Phoenix's GID (485), so the
rendered PDF was a Phoenix item from 2019 under an Apache Junction date.
"""
from __future__ import annotations

from local_news.adapters.legistar_calendar import LegistarCalendarAdapter


class AzApacheJunctionAdapter(LegistarCalendarAdapter):
    platform = "apachejunction"
    # this client's primary body is plain "City Council Meeting"; work and
    # special sessions are kept, closed executive sessions are not
    client = "apachejunction"
    council_tokens = ("city council", "special meeting of the apache junction")
    skip_tokens = ("executive session", "canceled", "cancelled")
