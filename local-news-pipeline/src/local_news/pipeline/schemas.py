# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Pydantic schemas: documents, facts (Redis compact format), drafts."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Document(BaseModel):
    """One new public record found by an adapter."""

    source_url: str
    doc_type: Literal["agenda", "minutes"] = "agenda"
    body_name: str
    meeting_date: date
    title: str = ""
    # Smaller document for the same meeting (e.g. CivicClerk's plain "Agenda"
    # next to an enormous "Agenda Packet"); used when the packet busts the page cap.
    alt_url: str | None = None
    # Documents the primary document links to (e.g. the staff reports behind an
    # agenda item). Filled in by an adapter once the links are known, stored as
    # reference sources so a reader can open the record behind the story.
    extra_sources: list[str] = Field(default_factory=list)


class FactItem(BaseModel):
    title: str
    summary: str = Field(default="", max_length=300)
    page: int | None = None
    quote: str = Field(default="", max_length=200)
    amounts: list[str] = Field(default_factory=list)
    addresses: list[str] = Field(default_factory=list)


class Vote(BaseModel):
    motion: str
    result: str = ""
    tally: str = ""
    page: int | None = None


class Facts(BaseModel):
    items: list[FactItem] = Field(default_factory=list)
    votes: list[Vote] = Field(default_factory=list)


class Draft(BaseModel):
    headline: str = Field(max_length=200)
    summary: str = Field(max_length=400)
    body: str
