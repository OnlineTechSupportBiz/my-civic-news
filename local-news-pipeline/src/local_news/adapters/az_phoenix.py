# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Legistar Web API adapter (Phoenix pilot).

source_url is the Legistar client slug (e.g. "phoenix") or a full API base
URL. Documents are Legistar matters; fetch() returns the matter's first
attachment PDF bytes. History rows (votes) are included in the title/text so
extract has them.
"""
from __future__ import annotations

import logging
from datetime import date, datetime
from urllib.parse import quote_plus

import httpx

from local_news.adapters.base import Adapter
from local_news.config import settings
from local_news.pipeline.schemas import Document

log = logging.getLogger(__name__)


class AzPhoenixAdapter(Adapter):
    platform = "legistar"

    def __init__(self, source_url: str | None) -> None:
        super().__init__(source_url)
        slug = self.source_url.rstrip("/").split("/")[-1]
        self._api = f"https://webapi.legistar.com/v1/{slug}"

    def _headers(self) -> dict:
        return {"User-Agent": settings.user_agent, "Accept": "application/json"}

    def list_new_documents(self, since: datetime) -> list[Document]:
        """Matters for council bodies (formal + policy) modified after `since`."""
        docs: list[Document] = []
        bodies = self._council_bodies()
        for body_id, body_name in bodies:
            matters = self._matters_for_body(body_id, since)
            for m in matters:
                docs.append(self._matter_to_doc(m, body_name))
        return docs

    def _council_bodies(self) -> list[tuple[int, str]]:
        try:
            resp = httpx.get(
                f"{self._api}/Bodies",
                headers=self._headers(),
                timeout=30,
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            log.warning("Legistar bodies failed: %s", exc)
            # Fallback: Phoenix known bodies.
            return [(138, "City Council Formal Meeting"), (181, "City Council Policy Session")]
        out = []
        for b in resp.json():
            name = b.get("BodyName") or ""
            lower = name.lower()
            if "city council" in lower and ("formal" in lower or "policy" in lower or "regular" in lower or lower.strip() == "city council"):
                out.append((b["BodyId"], name))
        return out or [(138, "City Council Formal Meeting")]

    def _matters_for_body(self, body_id: int, since: datetime, limit: int = 25) -> list[dict]:
        filt = f"MatterBodyId eq {body_id}"
        params = {
            "$filter": filt,
            "$orderby": "MatterId desc",
            # Cap per body so a 14-day window stays bounded (extract is the
            # expensive stage: one LLM call per matter).
            "$top": str(max(10, min(50, int(getattr(self, "max_matters", 50))))),
        }
        resp = httpx.get(
            f"{self._api}/Matters", headers=self._headers(), params=params, timeout=30
        )
        resp.raise_for_status()
        matters = resp.json()
        out = []
        since_dt = since.replace(tzinfo=None)
        for m in matters:
            # Prefer agenda/meeting dates; fall back to modification date.
            ref = m.get("MatterAgendaDate") or m.get("MatterMeetingDate") or m.get("MatterRevisionDate")
            if ref:
                try:
                    ref_dt = datetime.fromisoformat(ref.replace("Z", ""))
                except ValueError:
                    ref_dt = None
            else:
                ref_dt = None
            if ref_dt and ref_dt >= since_dt:
                out.append(m)
            elif not ref_dt:
                out.append(m)
        return out

    def _matter_to_doc(self, m: dict, body_name: str) -> Document:
        agenda = m.get("MatterAgendaDate") or m.get("MatterMeetingDate")
        meeting_date = (
            date.fromisoformat(agenda[:10]) if agenda else date.today()
        )
        matter_id = m.get("MatterId")
        title = m.get("MatterTitle") or f"Matter {matter_id}"
        type_name = m.get("MatterTypeName") or ""
        # Minutes-like matters have passed/adopted status with histories.
        status_name = (m.get("MatterStatusName") or "").lower()
        doc_type = "minutes" if any(
            s in status_name for s in ("passed", "adopted", "approved")
        ) else "agenda"
        return Document(
            source_url=self._report_url(matter_id, title),
            doc_type=doc_type,
            body_name=body_name or m.get("MatterBodyName") or "City Council",
            meeting_date=meeting_date,
            title=f"[{type_name}] {title}" if type_name else title,
        )

    def _report_url(self, matter_id: str, title: str) -> str:
        return (
            "https://phoenix.legistar.com/ViewReport.ashx"
            f"?M=R&N=TextL5&GID=485&ID={matter_id}&GUID=LATEST"
            f"&Title={quote_plus(title)}"
        )

    def fetch(self, document: Document) -> bytes:
        # Use the ViewReport PDF that the stored source_url points to;
        # fall back to the API attachment or matter metadata blob if needed.
        if "ViewReport.ashx" in document.source_url:
            import httpx as _httpx
            resp = _httpx.get(document.source_url,
                              headers={"User-Agent": settings.user_agent},
                              timeout=60)
            resp.raise_for_status()
            return resp.content
        matter_id = document.source_url.split("ID=")[-1].split("&")[0]
        resp = httpx.get(
            f"{self._api}/Matters/{matter_id}/Attachments",
            headers=self._headers(),
            timeout=30,
        )
        resp.raise_for_status()
        attachments = resp.json()
        if not attachments:
            return self._matter_meta(matter_id)
        return self._fetch_attachment(attachments[0])

    def _fetch_attachment(self, attachment: dict) -> bytes:
        url = attachment.get("MatterAttachmentHyperlink")
        if not url:
            raise ValueError("Attachment has no hyperlink")
        # Legistar attachment server rejects API Accept headers with 406.
        headers = {"User-Agent": settings.user_agent, "Accept": "application/pdf,*/*"}
        resp = httpx.get(url, headers=headers, timeout=60)
        resp.raise_for_status()
        return resp.content

    def _matter_meta(self, matter_id: str) -> bytes:
        """Fallback when a matter has no attachments: title + history text."""
        resp = httpx.get(
            f"{self._api}/Matters/{matter_id}", headers=self._headers(), timeout=30
        )
        resp.raise_for_status()
        m = resp.json()
        lines = [
            m.get("MatterTitle") or "",
            m.get("MatterStatusName") or "",
            m.get("MatterBodyName") or "",
            str(m.get("MatterAgendaDate") or "")[:10],
        ]
        hist = httpx.get(
            f"{self._api}/Matters/{matter_id}/Histories",
            headers=self._headers(),
            timeout=30,
        )
        if hist.status_code == 200:
            for h in hist.json():
                lines.append(
                    (h.get("MatterHistoryActionName") or "")
                    + ": "
                    + (h.get("MatterHistoryActionText") or "")
                )
        return "\n".join(lines).encode("utf-8")
