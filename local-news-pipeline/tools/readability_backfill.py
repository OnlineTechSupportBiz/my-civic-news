# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""One-off: re-run the readability pass over published articles still above grade."""
import re
import types

import httpx
import pymupdf

from local_news.config import settings
from local_news.pipeline import review as rv
from local_news.pipeline.check import check
from local_news.pipeline.llm import LlmClient
from local_news.pipeline.schemas import Document, Draft
from sqlalchemy import create_engine, text

e = create_engine(settings.database_url)
with e.connect() as c:
    rows = c.execute(text(
        """SELECT a.id,a.headline,a.summary,a.body,a.city_id,ci.name,a.meeting_date
           FROM articles a JOIN cities ci ON ci.id=a.city_id
           WHERE a.check_notes LIKE 'readability%' ORDER BY a.id""")).fetchall()
print('candidates', [r[0] for r in rows], flush=True)

for aid, head, summ, body, cid, cname, mdate in rows:
    with e.connect() as c:
        url = c.execute(text('SELECT url FROM source_urls WHERE article_id=:a '
                             'ORDER BY position LIMIT 1'), {'a': aid}).scalar()
    if not url:
        print(aid, 'no url', flush=True)
        continue
    try:
        resp = httpx.get(url, timeout=180, follow_redirects=True, verify=False,
                         headers={'User-Agent': settings.user_agent})
        resp.raise_for_status()
        raw = resp.content.decode('utf-8', 'ignore')
        if resp.content[:4] == b'%PDF':
            doc = pymupdf.open(stream=resp.content, filetype='pdf')
            raw = "\n".join(p.get_text() for p in doc)
    except Exception as ex:
        print(aid, 'fetch', type(ex).__name__, flush=True)
        continue
    ctx = types.SimpleNamespace(city=types.SimpleNamespace(id=cid, name=cname),
                                llm=LlmClient(), dry_run=True)
    d = Document(source_url=url, body_name="City Council", meeting_date=mdate, title="t")
    draft = Draft(headline=head, summary=summ, body=body)
    empty = types.SimpleNamespace(items=[], votes=[], model_dump=lambda: {})
    before = check(ctx, facts=empty, draft=draft, document=d, raw_text=raw)
    out, issues = rv._editor(ctx, facts=empty, document=d, current=draft,
                             raw_text=raw, check_result=before, issues=[])
    after = check(ctx, facts=empty, draft=out, document=d, raw_text=raw)
    print(aid, f'{before.readability_grade:.1f} -> {after.readability_grade:.1f}',
          '|', out.headline[:60], flush=True)
    with e.begin() as c:
        c.execute(text("UPDATE articles SET headline=:h,summary=:s,body=:b,"
                       "check_notes=:n WHERE id=:i"),
                  {'h': out.headline, 's': out.summary, 'b': out.body,
                   'n': after.notes[:1000], 'i': aid})
    print('   updated', aid, flush=True)
print('done', flush=True)
