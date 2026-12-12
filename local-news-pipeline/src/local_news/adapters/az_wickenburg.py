# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Wickenburg, AZ — DestinyHosted AgendaQuick board (id=94253).

Board: https://public.destinyhosted.com/94253/agenda/

Same AgendaQuick shape as San Luis, including the month-by-month walk of
``default.cfm?mt=ALL&month=M&year=Y`` and the ``agenda.cfm?seq=N`` links, so
only the council label differs: Wickenburg's body is the ``Common Council``
(``Common Council Regular Meeting``, ``Common Council Study Session``,
``Common Council Special Meeting``). Commissions (Airport, Finance, Parks,
Planning and Zoning) drop out because the label must contain ``common
council``.
"""
from __future__ import annotations

from local_news.adapters.az_sanluis import AzSanLuisAdapter


class AzWickenburgAdapter(AzSanLuisAdapter):
    platform = "wickenburg"

    COUNCIL = ("common council",)
