# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Wellton, AZ — CivicEngage AgendaCenter.

Source: https://www.welltonaz.gov/AgendaCenter
Links: /AgendaCenter/ViewFile/Agenda/_MMDDYYYY-NNN

Wellton labels council rows ``Town Council`` and files its Community Facilities
District board and work sessions under separate ids, so a ``town council``
match keeps the council packet and drops the rest.
"""
from __future__ import annotations

from local_news.adapters.az_benson import AzBensonAdapter


class AzWelltonAdapter(AzBensonAdapter):
    platform = "wellton"

    COUNCIL = ("town council",)

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url or "https://www.welltonaz.gov/AgendaCenter")

    def list_new_documents(self, since):
        docs = super().list_new_documents(since)
        for doc in docs:
            doc.body_name = "Town Council"
        return docs
