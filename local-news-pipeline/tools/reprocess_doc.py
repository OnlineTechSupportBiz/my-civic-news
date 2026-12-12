# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""One-off: re-process a single document through the full stage chain.

Used when a stored source hash blocks a rerun (CivicClerk re-generates the PDF
on every request, so the hash of a re-fetch never matches the one recorded at
ingest time). Builds the pipeline context by hand, bypassing the dedupe checks.

Usage: python tools/reprocess_doc.py <city-slug> <agendaId> <YYYY-MM-DD>
"""
import sys
from datetime import date, datetime

from sqlalchemy import create_engine, text

from local_news.config import settings
from local_news.db import City, get_session_factory
from local_news.pipeline.check import check
from local_news.pipeline.context import Ctx
from local_news.pipeline.draft import draft as make_draft
from local_news.pipeline.extract import extract
from local_news.pipeline.hashing import source_hash
from local_news.pipeline.ingest import Ingested
from local_news.pipeline.review import review
from local_news.pipeline.schemas import Document
from local_news.pipeline.store import store

slug, arg, mdate = sys.argv[1], sys.argv[2], date.fromisoformat(sys.argv[3])

engine = create_engine(settings.database_url)
with engine.connect() as conn:
    row = conn.execute(text("SELECT id, name, platform, source_url FROM cities WHERE slug=:s"),
                       {'s': slug}).fetchone()
city_id, city_name, platform, source_url = row
city = City(id=city_id, name=city_name, slug=slug, platform=platform, source_url=source_url)
ctx = Ctx(city=city)

if arg.startswith("http"):
    url = arg
else:
    base = (source_url or "").rstrip("/")
    url = f"{base}/Meetings/GetMeetingFileStream(fileId={int(arg)},plainText=false)"
doc = Document(source_url=url, body_name="City Council", meeting_date=mdate, title="",
               alt_url=sys.argv[4] if len(sys.argv) > 4 else None)
import httpx
raw = httpx.get(url, timeout=180, follow_redirects=True, verify=False,
                headers={"User-Agent": settings.user_agent}).content
path = settings.temp_dir / f"reproc-{city_id}.pdf"
path.write_bytes(raw)
h = source_hash(raw, url, mdate)
in_ = Ingested(document=doc, source_hash=h, temp_path=path)
print("fetched", len(raw), "bytes", hex(h))

facts = extract(ctx, in_)
if facts is None:
    print("extract returned nothing")
    sys.exit(1)
d = make_draft(ctx, facts=facts, document=doc, in_=in_)
d, cr = review(ctx, facts=facts, document=doc, draft=d, raw_text=getattr(in_, "raw_text", ""))
print("grade", round(cr.readability_grade, 1), "ok", cr.ok, "notes", cr.notes[:150])
aid = store(ctx, document=doc, source_hash=h, draft=d, check=cr)
ctx.facts.mark_processed(h)
print("stored", aid)

for tmp in {path, in_.temp_path}:
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
