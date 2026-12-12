# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Chino Valley, AZ — CivicClerk tenant ``chinovalleyaz`` (portal v2).

Chino Valley runs the newer CivicClerk portal, which differs from the older
tenants in two ways:

* the event listing is OData (``GET /v1/Events?$filter=eventDate ge …``
  returning ``{"value": [...]}``) instead of ``/Events/GetEventsList``;
* the body is the **Town Council**, so the council token is ``town council``.

Everything downstream is shared: ``/Events/{id}`` carries ``agendaId``,
``/Meetings/{agendaId}`` carries ``publishedFiles`` with a ready-made
``streamUrl`` on ``/Meetings/GetMeetingFileStream(fileId=…,plainText=false)``,
and the packet preferred over the plain agenda.
"""
from __future__ import annotations

from datetime import datetime
from urllib.parse import quote

from local_news.adapters.civicclerk import CivicClerkAdapter


class AzChinoValleyAdapter(CivicClerkAdapter):
    platform = "chinovalley"
    tenant = "chinovalleyaz"
    portal_host = "chinovalleyaz.portal.civicclerk.com"
    api_base = "https://chinovalleyaz.api.civicclerk.com/v1"

    body_label = "Town Council"
    extra_council_tokens = ("town council",)

    def _fetch_events(self, since: datetime) -> list[dict]:
        start = since.strftime("%Y-%m-%dT00:00:00Z")
        url = (f"{self._api}/Events?$filter="
               f"{quote(f'eventDate ge {start}')}&$orderby=eventDate desc&$top=100")
        return self._get(url).json().get("value", []) or []
