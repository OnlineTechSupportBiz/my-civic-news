# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Globe, AZ — DestinyHosted AgendaQuick board (id=45623).

Board: https://public.destinyhosted.com/45623/agenda/

Linked from globeaz.gov, which still publishes the older
``agenda_publish.cfm?id=45623`` address. Same AgendaQuick shape as San Luis —
month walk over ``default.cfm?mt=ALL&month=M&year=Y``, rows
``<h3>Month D, YYYY: <label>`` then ``agenda.cfm?seq=N`` — so only the platform
slug differs. Labels are ``City Council Regular Meeting`` / ``City Council
Special Meeting``; commissions, committees and the library board drop out
because the label must contain ``city council``.
"""
from __future__ import annotations

from local_news.adapters.az_sanluis import AzSanLuisAdapter


class AzGlobeAdapter(AzSanLuisAdapter):
    platform = "globe"

    COUNCIL = ("city council",)
