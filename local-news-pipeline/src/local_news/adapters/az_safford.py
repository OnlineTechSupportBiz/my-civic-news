# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Safford, AZ — CivicEngage AgendaCenter adapter.

Source: https://www.cityofsafford.us/AgendaCenter
Links: /AgendaCenter/ViewFile/Agenda/_MMDDYYYY-NNN (PDF)

Same CivicPlus AgendaCenter shape as Benson/Bisbee, so only the council labels
differ: Safford titles rows ``CITY COUNCIL MEETING / WORK SESSION / EXECUTIVE
SESSION``, ``CITY COUNCIL WORKSHOP``, ``CITY COUNCIL SPECIAL MEETING``,
``EMERGENCY COUNCIL MEETING`` — plus one long-standing ``CITY COUCIL MEETING``
typo. Subcommittees (Planning and Zoning, Parks and Rec, PSPRS, Pride of
Safford) and the multi-year 2019 boards drop out via the label filter.

The host is ``cityofsafford.us``, not a ``*.gov`` domain, so AgendaCenter can
be discovered under a different suffix than the other cities.
"""
from __future__ import annotations

from local_news.adapters.az_benson import AzBensonAdapter


class AzSaffordAdapter(AzBensonAdapter):
    platform = "safford"

    COUNCIL = ("city council", "coucil", "council meeting")
