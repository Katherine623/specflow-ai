from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from pydantic import BaseModel, ConfigDict, StringConstraints

from ..auth import Actor, check
from ..db import Version, now
from ..requests import current, find, scoped

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def tester(m: Actor):
    check(m.role in ("Engineer", "PM", "Admin"))
    return m


Tester = Annotated[object, Depends(tester)]


def get(s, m, model, ident, lock=False):
    q = scoped(model, m).where(model.id == str(ident))
    item = s.scalar(q.with_for_update().execution_options(populate_existing=True) if lock else q)
    check(item, "Not found", 404)
    return item


def add(s, m, model, /, **data):
    item = model(organization_id=m.organization_id, **data)
    s.add(item)
    s.flush()
    return item


def version(s, m, rid, vid=None, write=False):
    r = find(s, m, rid)
    if write:
        r = get(s, m, type(r), rid, True)
    v = get(s, m, Version, vid) if vid else current(s, r)
    check(v and v.requirement_id == r.id, "Not found", 404)
    check(not write or v.number == r.version, "Conflict. Please refresh.", 409)
    return r, v


def utc(raw):
    d = datetime.fromisoformat(raw) if isinstance(raw, str) else raw
    return d.astimezone(UTC).replace(tzinfo=None) if d and d.tzinfo else d


def ratio(a, b):
    return {"numerator": a, "denominator": b, "value": round(a * 100 / b, 1) if b else None}


def public(x, *keys):
    return {key: getattr(x, key) for key in ("id", "created_at", *keys)}


def req_url(r):
    return "/requirements/" + r.id


class Target(Body):
    requirement_id: UUID
    version_id: UUID


def stamp():
    return now().isoformat() + "Z"
