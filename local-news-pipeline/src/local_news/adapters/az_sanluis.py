# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""San Luis, AZ — DestinyHosted AgendaQuick board (id=72658).

Board: https://public.destinyhosted.com/72658/agenda/

Same AgendaQuick listing shape as Goodyear (``<h3>Month D, YYYY: <label>``
followed by an ``agenda.cfm?seq=N`` link), but the board's default view is the
current month only, so the list is walked month by month across the requested
window. Labels are ``Regular City Council Meeting`` / ``City Council Special
Meeting`` word order; boards that are not the council (Planning and Zoning,
IDA, committees) drop out because the label must contain ``city council``.
"""
from __future__ import annotations

from datetime import date, datetime

from local_news.adapters.az_goodyear import AzGoodyearAdapter
from local_news.pipeline.schemas import Document


class AzSanLuisAdapter(AzGoodyearAdapter):
    platform = "san-luis"

    COUNCIL = ("city council",)

    def list_new_documents(self, since: datetime) -> list[Document]:
        docs: list[Document] = []
        seen: set[int] = set()
        year, month = since.year, since.month
        today = date.today()
        while (year, month) <= (today.year, today.month):
            url = (f"{self._base}default.cfm?mt=ALL&month={month}&year={year}")
            resp = self._get(url)
            for seq, label, meeting_date in self._parse_list(resp.text):
                if seq in seen or meeting_date < since.date():
                    continue
                low = label.lower()
                if not any(c in low for c in self.COUNCIL) or "cancel" in low:
                    continue
                seen.add(seq)
                docs.append(
                    Document(
                        source_url=f"{self._base}agenda.cfm?seq={seq}",
                        doc_type="agenda",
                        body_name=label.strip(),
                        meeting_date=meeting_date,
                        title=label.strip(),
                    )
                )
            if month == 12:
                year, month = year + 1, 1
            else:
                month += 1
        docs.sort(key=lambda d: d.meeting_date, reverse=True)
        return docs
